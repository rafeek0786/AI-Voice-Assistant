"""No model or hardware needed: test the real pipe lifecycle and engine contract."""
from io import BytesIO
from types import SimpleNamespace
import json,struct,threading,time,sys,wave
import pytest
from assistant import neuraltts_pool as pool
from assistant import neuraltts_worker as worker
from assistant.commands import VoiceError

def wav():
    out=BytesIO()
    with wave.open(out,'wb') as f:f.setnchannels(1);f.setsampwidth(2);f.setframerate(24000);f.writeframes(b'\x01\x00'*100)
    return out.getvalue()

def frame(payload):return struct.pack('<I',len(payload))+payload

class Timer:
    instances=[]
    def __init__(self,seconds,callback):self.seconds=seconds;self.callback=callback;self.cancelled=False;self.daemon=False;self.started=False;Timer.instances.append(self)
    def start(self):self.started=True
    def cancel(self):self.cancelled=True

class Child:
    def __init__(self,data):self.stdin=BytesIO();self.stdout=BytesIO(data);self.returncode=None;self.kills=0;self.waits=[]
    def poll(self):return self.returncode
    def kill(self):self.kills+=1;self.returncode=-1
    def wait(self,timeout=None):self.waits.append(timeout);return self.returncode

@pytest.fixture
def fixture(monkeypatch):
    Timer.instances=[];monkeypatch.setattr(pool.threading,'Timer',Timer)
    children=[];calls=[]
    def spawn(*args,**kwargs):
        child=Child(frame(wav())*4);children.append(child);calls.append((args,kwargs));return child
    monkeypatch.setattr(pool.subprocess,'Popen',spawn)
    instance=pool.SpeechPool()
    yield instance,children,calls
    instance.shutdown()

def test_second_request_reuses_one_child_and_preserves_quality_parameters(fixture,tmp_path):
    p,children,calls=fixture
    assert p.synthesize('Private first text',directory=tmp_path)==wav()
    assert p.synthesize('Second text','bm_lewis',1.2,directory=tmp_path)==wav()
    assert len(children)==1
    args,kwargs=calls[0]
    assert args[0][-1]=='--serve' and 'Private first text' not in str(args)
    assert kwargs['stderr']==pool.subprocess.DEVNULL and kwargs['bufsize']==0
    requests=[json.loads(line) for line in children[0].stdin.getvalue().splitlines()]
    assert requests[0]['text']=='Private first text'
    assert requests[1]['voice']=='bm_lewis' and requests[1]['speed']==1.2
    assert Timer.instances[-1].seconds==90 and Timer.instances[-1].daemon

def test_idle_closes_only_owned_worker_and_old_timer_cannot_close_reused_child(fixture,tmp_path):
    p,children,_=fixture;p.synthesize('First',directory=tmp_path);old=Timer.instances[-1]
    p.synthesize('Second',directory=tmp_path);old.callback();assert children[0].kills==0
    Timer.instances[-1].callback()
    assert children[0].kills==1 and p.process is None
    assert children[0].stdin.closed and children[0].stdout.closed

def test_idle_never_kills_busy_generation(fixture,tmp_path):
    p,children,_=fixture;p.synthesize('First',directory=tmp_path)
    p.lock.acquire()
    try:Timer.instances[-1].callback();assert children[0].kills==0
    finally:p.lock.release()

def test_busy_generation_is_bounded_not_queued(fixture,tmp_path):
    p,children,_=fixture;p.lock.acquire()
    try:
        with pytest.raises(VoiceError,match='already running'):p.synthesize('First',directory=tmp_path)
        assert p.preload(tmp_path) is False and children==[]
    finally:p.lock.release()

@pytest.mark.parametrize('data',[struct.pack('<I',0),struct.pack('<I',pool.MAX_AUDIO+1),struct.pack('<I',100)+b'short'])
def test_zero_oversize_or_truncated_frame_stops_child(fixture,monkeypatch,tmp_path,data):
    p,_,_=fixture;child=Child(data);monkeypatch.setattr(pool.subprocess,'Popen',lambda *a,**k:child)
    with pytest.raises(VoiceError):p.synthesize('First',directory=tmp_path)
    assert child.kills==1 and p.process is None

def test_timeout_kills_owned_worker_unblocks_pipe_and_allows_next_request(fixture,monkeypatch,tmp_path):
    p,_,_=fixture;released=threading.Event();child=Child(b'')
    class Blocked:
        def read(self,size):released.wait(2);return b''
        def close(self):released.set()
    child.stdout=Blocked()
    def kill():child.kills+=1;child.returncode=-1;released.set()
    child.kill=kill
    monkeypatch.setattr(pool.subprocess,'Popen',lambda *a,**k:child)
    monkeypatch.setattr(pool,'GENERATION_SECONDS',.01)
    with pytest.raises(VoiceError,match='timed out'):p.synthesize('Private text',directory=tmp_path)
    assert child.kills==1 and p.process is None and not p.lock.locked()
    next_child=Child(frame(wav()));monkeypatch.setattr(pool.subprocess,'Popen',lambda *a,**k:next_child)
    assert p.synthesize('Recovered',directory=tmp_path)==wav()

def test_preload_background_initializes_same_real_worker_for_next_request(fixture,tmp_path):
    p,children,_=fixture
    assert p.preload(tmp_path) is True
    assert p.lock.acquire(timeout=2)
    p.lock.release()
    assert len(children)==1
    assert p.preload(tmp_path) is False
    assert p.synthesize('Actual answer',directory=tmp_path)==wav()
    assert len(children)==1
    requests=[json.loads(line) for line in children[0].stdin.getvalue().splitlines()]
    assert [r['text'] for r in requests]==['Ready.','Actual answer']

def test_changed_directory_restarts_owned_child(fixture,tmp_path):
    p,children,_=fixture;p.synthesize('First',directory=tmp_path/'one');p.synthesize('Second',directory=tmp_path/'two')
    assert len(children)==2 and children[0].kills==1

def test_shutdown_is_idempotent(fixture,tmp_path):
    p,children,_=fixture;p.synthesize('First',directory=tmp_path);p.shutdown();p.shutdown()
    assert children[0].kills==1 and p.process is None

def test_worker_reuses_onnx_cpu_engine_but_verifies_assets_every_request(monkeypatch,tmp_path):
    import numpy as np
    import assistant.neuraltts
    verifications=[];sessions=[];creations=[];options=[]
    monkeypatch.setattr(assistant.neuraltts,'verify_models',lambda d:verifications.append(d))
    class Options:
        def __init__(self):options.append(self)
    def inference(path,**kwargs):sessions.append((path,kwargs));return object()
    class Kokoro:
        @staticmethod
        def from_session(session,voices):return Kokoro()
        def create(self,text,**kwargs):creations.append((text,kwargs));return np.array([.1,-.1]*100,dtype=np.float32),24000
    monkeypatch.setitem(sys.modules,'onnxruntime',SimpleNamespace(SessionOptions=Options,ExecutionMode=SimpleNamespace(ORT_SEQUENTIAL='sequential'),InferenceSession=inference))
    monkeypatch.setitem(sys.modules,'kokoro_onnx',SimpleNamespace(Kokoro=Kokoro))
    engine=worker.SpeechEngine()
    for text,voice,speed in [('One','bm_george',1.0),('Two','bm_lewis',1.2)]:
        payload=engine.synthesize(dict(text=text,voice=voice,speed=speed,directory=str(tmp_path)))
        with wave.open(BytesIO(payload),'rb') as f:assert f.getnchannels()==1 and f.getsampwidth()==2 and f.getframerate()==24000
    assert len(verifications)==2 and len(sessions)==1
    assert options[0].intra_op_num_threads==2 and options[0].inter_op_num_threads==1 and options[0].execution_mode=='sequential'
    assert sessions[0][1]['providers']==['CPUExecutionProvider']
    assert creations[-1]==('Two',dict(voice='bm_lewis',speed=1.2,lang='en-gb'))

def test_worker_pin_verification_failure_prevents_cached_engine_use(monkeypatch,tmp_path):
    import assistant.neuraltts
    engine=worker.SpeechEngine();engine.engine=SimpleNamespace(create=lambda *a,**k:pytest.fail('unverified model must never run'));engine.directory=tmp_path.resolve()
    def reject(directory):raise VoiceError('Changed model')
    monkeypatch.setattr(assistant.neuraltts,'verify_models',reject)
    with pytest.raises(VoiceError):engine.synthesize(dict(text='One',voice='bm_george',speed=1,directory=str(tmp_path)))

def test_serve_frames_real_audio_and_zero_failure_without_text_logs(monkeypatch):
    requests=[]
    def generate(self,request):
        requests.append(request)
        if request.get('fail'):raise RuntimeError('Private text must not leak')
        return wav()
    monkeypatch.setattr(worker.SpeechEngine,'synthesize',generate)
    source=BytesIO(b'{"text":"private"}\n{"fail":true}\n{"text":"again"}\n');target=BytesIO()
    worker.serve(source,target)
    assert target.getvalue()==frame(wav())+struct.pack('<I',0)+frame(wav()) and len(requests)==3

def test_serve_rejects_oversized_protocol_message(monkeypatch):
    monkeypatch.setattr(worker.SpeechEngine,'synthesize',lambda *a:pytest.fail('oversized request'))
    target=BytesIO();worker.serve(BytesIO(b'x'*(worker.MAX_REQUEST+1)+b'\n'),target)
    assert target.getvalue()==struct.pack('<I',0)

@pytest.mark.parametrize('text,voice,speed',[('','bm_george',1),('x'*601,'bm_george',1),('One','system',1),('One','bm_george',True),('One','bm_george',float('nan')),('One','bm_george',2)])
def test_worker_quality_validation_precedes_loading(monkeypatch,tmp_path,text,voice,speed):
    import assistant.neuraltts
    monkeypatch.setattr(assistant.neuraltts,'verify_models',lambda d:pytest.fail('invalid request must not load or verify model'))
    with pytest.raises(ValueError):worker.SpeechEngine().synthesize(dict(text=text,voice=voice,speed=speed,directory=str(tmp_path)))

def test_one_shot_mode_retains_raw_wav_contract(monkeypatch):
    monkeypatch.setattr(worker.sys,'argv',['assistant.neuraltts_worker'])
    monkeypatch.setattr(worker.sys,'stdin',SimpleNamespace(buffer=BytesIO(b'{"text":"One"}')))
    target=BytesIO();monkeypatch.setattr(worker.sys,'stdout',SimpleNamespace(buffer=target))
    monkeypatch.setattr(worker.SpeechEngine,'synthesize',lambda self,request:wav())
    worker.main();assert target.getvalue()==wav()

def test_first_user_generation_waits_only_for_active_preload_and_reuses_child(fixture,monkeypatch,tmp_path):
    p,_,_=fixture;entered=threading.Event();release=threading.Event();wait_entered=threading.Event()
    child=Child(frame(wav())*2);raw=child.stdout
    class Gated:
        first=True
        def read(self,size):
            if self.first:
                self.first=False;entered.set();assert release.wait(2)
            return raw.read(size)
        def close(self):release.set();raw.close()
    child.stdout=Gated();monkeypatch.setattr(pool.subprocess,'Popen',lambda *a,**k:child)
    native_wait=p.preload_done.wait
    def watched_wait(timeout=None):wait_entered.set();return native_wait(timeout)
    monkeypatch.setattr(p.preload_done,'wait',watched_wait)
    assert p.preload(tmp_path) and entered.wait(2)
    assert p.status()=={'warm':False,'preloading':True,'idle_seconds':90}
    result={}
    def actual():
        try:result['audio']=p.synthesize('Actual first user answer',directory=tmp_path)
        except Exception as error:result['error']=error
    thread=threading.Thread(target=actual);thread.start()
    assert wait_entered.wait(2) and 'audio' not in result
    release.set();thread.join(timeout=2)
    assert not thread.is_alive() and result=={'audio':wav()} and child.kills==0
    assert p.status()=={'warm':True,'preloading':False,'idle_seconds':90}
    assert len(child.stdin.getvalue().splitlines())==2

def test_preload_wait_is_bounded_by_overall_generation_deadline(fixture,monkeypatch,tmp_path):
    p,children,_=fixture;p.lock.acquire();p.preloading=True;p.preload_done.clear()
    monkeypatch.setattr(pool,'GENERATION_SECONDS',.01)
    try:
        with pytest.raises(VoiceError,match='deadline expired awaiting preload'):p.synthesize('First answer',directory=tmp_path)
        assert children==[] # waiting does not spawn another worker or kill the preloader
    finally:p.preloading=False;p.preload_done.set();p.lock.release()

def test_remaining_deadline_is_shared_after_preload_wait(fixture,monkeypatch,tmp_path):
    p,_,_=fixture;p.lock.acquire();p.preloading=True;clock=[100.0];deadlines=[]
    monkeypatch.setattr(pool.time,'monotonic',lambda:clock[0])
    def completed(timeout=None):
        assert timeout==60
        clock[0]=115.0;p.preloading=False;p.lock.release();return True
    monkeypatch.setattr(p.preload_done,'wait',completed)
    monkeypatch.setattr(p,'_generate',lambda *args,deadline=None:deadlines.append(deadline) or wav())
    assert p.synthesize('Answer',directory=tmp_path)==wav()
    assert deadlines==[160.0] # not 175: waiting consumes the same 60-second budget

def test_status_becomes_cold_after_idle_shutdown_or_child_exit(fixture,tmp_path):
    p,children,_=fixture;assert p.status()=={'warm':False,'preloading':False,'idle_seconds':90}
    p.synthesize('First',directory=tmp_path);assert p.status()['warm']
    children[0].returncode=1;assert p.status()['warm'] is False
    p.synthesize('Second',directory=tmp_path);assert p.status()['warm']
    Timer.instances[-1].callback();assert p.status()['warm'] is False

def test_invalid_wav_never_marks_worker_warm(fixture,monkeypatch,tmp_path):
    p,_,_=fixture;child=Child(frame(b'x'*100));monkeypatch.setattr(pool.subprocess,'Popen',lambda *a,**k:child)
    with pytest.raises(VoiceError):p.synthesize('First',directory=tmp_path)
    assert p.status()=={'warm':False,'preloading':False,'idle_seconds':90} and child.kills==1
