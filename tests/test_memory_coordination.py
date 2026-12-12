import importlib.util
from pathlib import Path
from types import SimpleNamespace
import pytest
from assistant import local_llm
from assistant.neuraltts_pool import SpeechPool


def test_speech_release_does_not_interrupt_busy_worker(monkeypatch):
 p=SpeechPool();calls=[]
 monkeypatch.setattr(p,'_stop',lambda:calls.append(True))
 p.lock.acquire()
 try:assert not p.release_if_idle()
 finally:p.lock.release()
 assert not calls
 assert p.release_if_idle() and calls==[True]


def test_model_release_does_not_interrupt_busy_inference(tmp_path):
 p=local_llm.VerifiedModelEngine(tmp_path)
 p._lock.acquire()
 try:assert not p.release_if_idle()
 finally:p._lock.release()
 assert p.release_if_idle()


def setup_script():
 path=Path(__file__).resolve().parents[1]/'scripts/setup_assistant.py'
 spec=importlib.util.spec_from_file_location('setup_memory_fixture',path)
 m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m


def test_verify_only_never_installs_or_creates_models(tmp_path,monkeypatch):
 m=setup_script();calls=[]
 monkeypatch.setattr(m,'private_home',lambda:tmp_path)
 monkeypatch.setattr(m,'install',lambda *a,**k:pytest.fail('must not install'))
 monkeypatch.setattr(m,'verify',lambda play:calls.append(play))
 monkeypatch.setattr(m.sys,'argv',['setup_assistant.py','--verify-only','--play-audio'])
 m.main()
 assert calls==[True] and not list(tmp_path.iterdir())


def test_failure_stops_before_voice(monkeypatch):
 import subprocess
 m=setup_script();calls=[]
 def run(command,**kw):
  calls.append(command);assert kw==dict(timeout=180,check=False)
  return SimpleNamespace(returncode=1)
 monkeypatch.setattr(subprocess,'run',run)
 with pytest.raises(RuntimeError,match='later phases were not started'):m.verify(True)
 assert len(calls)==1 and calls[0][-1]=='model'


def test_verification_runs_sequential_processes(monkeypatch):
 import subprocess
 m=setup_script();calls=[]
 monkeypatch.setattr(subprocess,'run',lambda command,**kw:(calls.append(command) or SimpleNamespace(returncode=0)))
 m.verify(True)
 assert calls[0][-1]=='model' and calls[1][-2:]==['voice','--play-audio']


def test_cold_load_rechecks_unchanged_ram_gate(tmp_path,monkeypatch):
 p=local_llm.VerifiedModelEngine(tmp_path,memory=lambda:500*1024**2)
 calls=[]
 monkeypatch.setattr('assistant.neuraltts_pool.release_if_idle',lambda:calls.append(True))
 assert '1.2 GiB' in p.answer('Question')[1]
 assert calls==[True] and not p.status()['loaded']
