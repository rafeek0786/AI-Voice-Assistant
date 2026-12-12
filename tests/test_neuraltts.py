from io import BytesIO
import wave
from types import SimpleNamespace
import pytest
from assistant import neuraltts as t
from assistant.commands import VoiceError

def audio():
 out=BytesIO()
 with wave.open(out,'wb') as w:w.setnchannels(1);w.setsampwidth(2);w.setframerate(24000);w.writeframes(b"\x01\x00"*24000)
 return out.getvalue()
@pytest.mark.parametrize('text,voice,speed',[('', 'bm_george',1),('x'*601,'bm_george',1),('ok','actor',1),('ok','bm_george',True),('ok','bm_george',float('nan')),('ok','bm_george',2)])
def test_invalid_neural_requests_never_spawn(text,voice,speed,monkeypatch):
 monkeypatch.setattr(t.subprocess,'run',lambda *a,**k:pytest.fail('must not spawn'))
 with pytest.raises(VoiceError):t.synthesize(text,voice,speed)
def test_private_guard_failure_does_not_load_or_substitute(monkeypatch):
 monkeypatch.setattr(t,'model_directory',lambda:(_ for _ in ()).throw(RuntimeError('ACL blocked')))
 monkeypatch.setattr(t.subprocess,'run',lambda *a,**k:pytest.fail('must not spawn'))
 assert t.status()['ready'] is False
 with pytest.raises(VoiceError):t.synthesize('Hello')
def test_model_digest_rejects_modified_and_missing(tmp_path,monkeypatch):
 import hashlib
 monkeypatch.setattr(t,'ASSETS',{'test.bin':(3,hashlib.sha256(b'abc').hexdigest())})
 with pytest.raises(VoiceError):t.verify_models(tmp_path)
 (tmp_path/'test.bin').write_bytes(b'abc');t.verify_models(tmp_path)
 (tmp_path/'test.bin').write_bytes(b'xyz')
 with pytest.raises(VoiceError):t.verify_models(tmp_path)
def test_valid_speech_uses_bounded_pool_without_subprocess_text_args(tmp_path,monkeypatch):
 monkeypatch.setattr(t,'model_directory',lambda:tmp_path);monkeypatch.setattr(t,'verify_models',lambda d:None)
 monkeypatch.setattr('psutil.virtual_memory',lambda:SimpleNamespace(available=2*1024**3))
 calls=[]
 def pooled(text,voice,speed,*,directory):calls.append((text,voice,speed,directory));return audio()
 monkeypatch.setattr('assistant.neuraltts_pool.synthesize',pooled)
 assert t.synthesize('Private spoken text')==audio()
 assert calls==[('Private spoken text','bm_george',1.0,tmp_path)]
def test_resource_gate_and_no_silent_fallback(tmp_path,monkeypatch):
 monkeypatch.setattr(t,'model_directory',lambda:tmp_path);monkeypatch.setattr(t,'verify_models',lambda d:None)
 monkeypatch.setattr('psutil.virtual_memory',lambda:SimpleNamespace(available=500*1024**2))
 monkeypatch.setattr(t.subprocess,'run',lambda *a,**k:pytest.fail('no worker with insufficient RAM'))
 with pytest.raises(VoiceError,match='RAM'):t.synthesize('Hello')
def test_explicit_system_fallback_only(monkeypatch):
 monkeypatch.setattr('assistant.audio.synthesize',lambda text:b'explicit-system-voice')
 assert t.synthesize('Hello','system')==b'explicit-system-voice'

def setup_module_fixture(monkeypatch):
 import importlib.util,hashlib
 from pathlib import Path
 file=Path(__file__).resolve().parents[1]/'scripts/setup_voice.py'
 spec=importlib.util.spec_from_file_location('voice_setup_fixture',file);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
 monkeypatch.setattr(m,'ASSETS',{'voice.bin':(3,hashlib.sha256(b'abc').hexdigest())})
 return m

def test_completed_partial_promoted_only_after_digest(tmp_path,monkeypatch):
 m=setup_module_fixture(monkeypatch);(tmp_path/'voice.bin.download').write_bytes(b'abc')
 monkeypatch.setattr(m.urllib.request,'urlopen',lambda *a,**k:pytest.fail('no redownload'))
 m.setup(tmp_path);assert (tmp_path/'voice.bin').read_bytes()==b'abc';assert not (tmp_path/'voice.bin.download').exists()
def test_incomplete_retained_without_explicit_repair(tmp_path,monkeypatch):
 m=setup_module_fixture(monkeypatch);partial=tmp_path/'voice.bin.download';partial.write_bytes(b'a')
 with pytest.raises(SystemExit,match='incomplete'):m.setup(tmp_path)
 assert partial.read_bytes()==b'a';assert not (tmp_path/'voice.bin').exists()
def test_explicit_repair_preserves_partial_and_verifies_new(tmp_path,monkeypatch):
 m=setup_module_fixture(monkeypatch);(tmp_path/'voice.bin.download').write_bytes(b'a')
 monkeypatch.setattr(m.urllib.request,'urlopen',lambda *a,**k:BytesIO(b'abc'))
 m.setup(tmp_path,repair=True)
 assert (tmp_path/'voice.bin').read_bytes()==b'abc';saved=list(tmp_path.glob('voice.bin.incomplete-*'));assert len(saved)==1;assert saved[0].read_bytes()==b'a'
def test_mismatched_existing_model_never_overwritten(tmp_path,monkeypatch):
 m=setup_module_fixture(monkeypatch);(tmp_path/'voice.bin').write_bytes(b'xyz')
 with pytest.raises(SystemExit,match='retained'):m.setup(tmp_path,repair=True)
 assert (tmp_path/'voice.bin').read_bytes()==b'xyz'
def test_concurrent_setup_refuses_before_changes(tmp_path,monkeypatch):
 m=setup_module_fixture(monkeypatch);d=tmp_path/'models';d.mkdir();lock=d/'.voice-setup.lock';lock.write_text('123')
 monkeypatch.setattr(m,'private_home',lambda:tmp_path);monkeypatch.setattr(m.sys,'argv',['setup_voice.py'])
 with pytest.raises(SystemExit,match='Another voice setup'):m.main()
 assert lock.read_text()=='123';assert list(d.iterdir())==[lock]

def test_common_reply_cache_reuses_quality_but_still_verifies_assets(tmp_path,monkeypatch):
 t._CACHE.clear();checked=[];generated=[]
 monkeypatch.setattr(t,'model_directory',lambda:tmp_path);monkeypatch.setattr(t,'verify_models',lambda d:checked.append(d))
 monkeypatch.setattr('psutil.virtual_memory',lambda:SimpleNamespace(available=2*1024**3))
 def generate(*a,**k):generated.append(a);return audio()
 monkeypatch.setattr('assistant.neuraltts_pool.synthesize',generate)
 assert t.synthesize('Ready.')==t.synthesize('Ready.')==audio();assert len(generated)==1;assert len(checked)==2
 t.synthesize('Ready.','bm_lewis');assert len(generated)==2
 t._CACHE.clear()
def test_private_dynamic_answers_are_not_cached(tmp_path,monkeypatch):
 t._CACHE.clear();calls=[]
 monkeypatch.setattr(t,'model_directory',lambda:tmp_path);monkeypatch.setattr(t,'verify_models',lambda d:None)
 monkeypatch.setattr('psutil.virtual_memory',lambda:SimpleNamespace(available=2*1024**3))
 monkeypatch.setattr('assistant.neuraltts_pool.synthesize',lambda *a,**k:calls.append(a) or audio())
 t.synthesize('Your temporary private answer');t.synthesize('Your temporary private answer');assert len(calls)==2;assert not t._CACHE
