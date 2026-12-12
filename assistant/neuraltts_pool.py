"""Reused, short-lived private speech child. Callers must verify storage/assets first."""
from __future__ import annotations
import atexit, json, struct, subprocess, sys, threading, time, wave
from io import BytesIO
from pathlib import Path
from .commands import VoiceError
MAX_AUDIO=10*1024*1024
GENERATION_SECONDS=60
IDLE_SECONDS=90

class SpeechPool:
    def __init__(self):
        self.lock=threading.Lock();self.meta_lock=threading.Lock();self.warm=False;self.preloading=False;self.preload_done=threading.Event();self.preload_done.set();self.process=None;self.directory=None;self.timer=None;self.epoch=0
    def _cancel_idle(self):
        self.epoch+=1
        if self.timer is not None:self.timer.cancel();self.timer=None
    def _stop(self):
        self._cancel_idle();p=self.process;self.process=None;self.directory=None
        with self.meta_lock:self.warm=False
        if p is None:return
        try:
            if p.poll() is None:p.kill() # only this pool's Popen child, never an unrelated process
            p.wait(timeout=2)
        except (OSError,subprocess.SubprocessError):pass
        for stream in (p.stdin,p.stdout):
            try:stream.close()
            except (OSError,AttributeError):pass
    def _arm_idle(self):
        self._cancel_idle();epoch=self.epoch;p=self.process
        def expire():
            if not self.lock.acquire(False):return # a busy generation always rearms its own idle timer
            try:
                if self.epoch==epoch and self.process is p:self._stop()
            finally:self.lock.release()
        self.timer=threading.Timer(IDLE_SECONDS,expire);self.timer.daemon=True;self.timer.start()
    def _spawn(self,directory):
        self.process=subprocess.Popen([sys.executable,'-m','assistant.neuraltts_worker','--serve'],
            cwd=Path(__file__).resolve().parents[1],stdin=subprocess.PIPE,stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,bufsize=0,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        self.directory=directory
    @staticmethod
    def _read_exact(stream,size):
        chunks=[];remaining=size
        while remaining:
            chunk=stream.read(remaining)
            if not chunk:raise VoiceError('Neural speech worker stopped before returning complete audio.')
            chunks.append(chunk);remaining-=len(chunk)
        return b''.join(chunks)
    def _generate(self,text,voice,speed,directory,deadline=None):
        # Caller owns self.lock throughout child creation, I/O and cleanup.
        deadline=time.monotonic()+GENERATION_SECONDS if deadline is None else deadline
        if time.monotonic()>=deadline:raise VoiceError('Neural speech deadline expired while awaiting preload; no audio substituted.')
        directory=str(Path(directory).resolve())
        self._cancel_idle()
        if self.process is not None and (self.directory!=directory or self.process.poll() is not None):self._stop()
        try:
            if self.process is None:self._spawn(directory)
            p=self.process;done=threading.Event();result={}
            request=json.dumps(dict(text=text,voice=voice,speed=speed,directory=directory),ensure_ascii=True).encode('utf-8')+b'\n'
            if len(request)>8192:raise VoiceError('Speech request exceeds its private pipe bound.')
            def exchange():
                try:
                    # Raw pipes can write partial buffers; keep the request bounded.
                    view=memoryview(request)
                    while view:
                        sent=p.stdin.write(view)
                        if not sent:raise OSError('Speech request pipe closed.')
                        view=view[sent:]
                    p.stdin.flush()
                    size=struct.unpack('<I',self._read_exact(p.stdout,4))[0]
                    if not 100<=size<=MAX_AUDIO:raise VoiceError('Neural speech worker failed or returned an invalid audio bound.')
                    result['audio']=self._read_exact(p.stdout,size)
                except Exception as error:result['error']=error
                finally:done.set()
            thread=threading.Thread(target=exchange,name='jarvis-speech-pipe',daemon=True);thread.start()
            if not done.wait(max(0,deadline-time.monotonic())):
                self._stop();thread.join(timeout=2)
                raise VoiceError('Neural speech timed out at 60 seconds; owned worker stopped and no audio substituted.')
            if 'error' in result:raise result['error']
            with wave.open(BytesIO(result['audio']),'rb') as audio:
                if audio.getnchannels()!=1 or audio.getsampwidth()!=2 or not 8000<=audio.getframerate()<=48000 or audio.getnframes()==0:raise VoiceError('Neural worker returned invalid WAV audio.')
                if len(audio.readframes(audio.getnframes()))!=audio.getnframes()*2:raise VoiceError('Neural worker returned truncated WAV audio.')
            with self.meta_lock:self.warm=True
            self._arm_idle()
            return result['audio']
        except BaseException:
            self._stop()
            raise
    def synthesize(self,text,voice='bm_george',speed=1.0,*,directory):
        deadline=time.monotonic()+GENERATION_SECONDS
        if not self.lock.acquire(False):
            with self.meta_lock:preloading=self.preloading
            if not preloading:raise VoiceError('One neural speech generation is already running.')
            if not self.preload_done.wait(max(0,deadline-time.monotonic())):raise VoiceError('Neural speech deadline expired awaiting preload; no audio substituted.')
            if not self.lock.acquire(False):raise VoiceError('One neural speech generation is already running.')
        try:return self._generate(text,voice,speed,directory,deadline=deadline)
        except (OSError,subprocess.SubprocessError,wave.Error) as error:raise VoiceError('Private neural speech worker unavailable; no audio substituted.') from error
        finally:self.lock.release()
    def preload(self,directory):
        # Reserve before spawning the daemon: at most one preload/generation.
        if not self.lock.acquire(False):return False
        if self.process is not None and self.process.poll() is None:
            self.lock.release();return False
        with self.meta_lock:self.preloading=True;self.preload_done.clear()
        def finish_preload():
            with self.meta_lock:
                self.lock.release();self.preloading=False;self.preload_done.set()
        def warm():
            try:self._generate('Ready.','bm_george',1.0,directory)
            except Exception:pass # startup is optional; the next real request reports errors honestly
            finally:finish_preload()
        try:threading.Thread(target=warm,name='jarvis-speech-preload',daemon=True).start()
        except BaseException:finish_preload();raise
        return True
    def status(self):
        with self.meta_lock:
            p=self.process
            return {'warm':bool(self.warm and p is not None and p.poll() is None),'preloading':self.preloading,'idle_seconds':IDLE_SECONDS}
    def release_if_idle(self):
        if not self.lock.acquire(False):return False
        try:
            self._stop()
            return True
        finally:self.lock.release()
    def shutdown(self):
        with self.lock:self._stop()

_POOL=SpeechPool()
def synthesize(text,voice='bm_george',speed=1.0,*,directory):return _POOL.synthesize(text,voice,speed,directory=directory)
def preload(directory):return _POOL.preload(directory)
def status():return _POOL.status()
def shutdown():_POOL.shutdown()
atexit.register(shutdown)

def release_if_idle():return _POOL.release_if_idle()
