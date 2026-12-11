from io import BytesIO
import json,wave
import numpy as np,pytest
from assistant.audio import validate_wav,transcribe
from assistant.commands import VoiceError
from assistant.reporting import history_json,history_csv

def wav(samples,rate=16000):
    out=BytesIO()
    with wave.open(out,'wb') as audio:audio.setnchannels(1);audio.setsampwidth(2);audio.setframerate(rate);audio.writeframes(np.asarray(samples,dtype='<i2').tobytes())
    return out.getvalue()

def test_silence_bad_format_and_long_audio_rejected():
    for data in (b'invalid',wav(np.zeros(16000)),wav(np.ones(16*16000)*100)):
        with pytest.raises(VoiceError):validate_wav(data)
    with pytest.raises(VoiceError):transcribe(wav(np.zeros(16000)))

def test_valid_pcm_and_truncated_header_validation():
    payload=wav(np.ones(16000)*100)
    assert validate_wav(payload)==1
    with pytest.raises(VoiceError):validate_wav(payload[:-100])

def test_actual_offline_model_initializes_without_network():
    from pocketsphinx import Decoder
    decoder=Decoder(samprate=16000,loglevel='ERROR')
    assert decoder.get_logmath() is not None

def test_asr_adapter_uses_offline_api_and_propagates_errors(monkeypatch):
    import speech_recognition as sr
    seen=[]
    def recognize(self,audio,language):seen.append(language);return 'what time is it'
    monkeypatch.setattr(sr.Recognizer,'recognize_sphinx',recognize)
    assert transcribe(wav(np.ones(16000)*100))=='what time is it' and seen==['en-US']
    def unknown(*a,**k):raise sr.UnknownValueError()
    monkeypatch.setattr(sr.Recognizer,'recognize_sphinx',unknown)
    with pytest.raises(VoiceError,match='could not understand'):transcribe(wav(np.ones(16000)*100))

def test_history_exports_formula_safe_and_no_audio():
    rows=[{'source':'Typed input','command':'=1+1','response':'Unsupported','timestamp_utc':'2026-01-01T00:00:00Z'}]
    assert "'=1+1" in history_csv(rows).decode()
    assert json.loads(history_json(rows))['history']==rows

def test_tts_adapter_keeps_text_off_arguments_and_cleans_owned_file(tmp_path,monkeypatch):
    import assistant.audio as module
    from pathlib import Path
    from types import SimpleNamespace
    monkeypatch.setattr(module,'private_home',lambda:tmp_path)
    observed={}
    def worker(args,**kwargs):
        observed['args']=args;observed['request']=json.loads(kwargs['input']);assert not kwargs.get('shell',False)
        Path(args[-1]).write_bytes(wav(np.ones(16000)*100))
        return SimpleNamespace(returncode=0)
    monkeypatch.setattr(module.subprocess,'run',worker)
    assert module.synthesize('Synthetic adapter fixture').startswith(b'RIFF')
    assert observed['request']['text']=='Synthetic adapter fixture'
    assert 'Synthetic adapter fixture' not in ' '.join(map(str,observed['args']))
    assert list(tmp_path.iterdir())==[]

def test_tts_worker_failure_and_timeout_are_honest(tmp_path,monkeypatch):
    import assistant.audio as module
    from types import SimpleNamespace
    monkeypatch.setattr(module,'private_home',lambda:tmp_path)
    monkeypatch.setattr(module.subprocess,'run',lambda *a,**k:SimpleNamespace(returncode=1))
    with pytest.raises(VoiceError,match='no audio was fabricated'):module.synthesize('Synthetic fixture')
    assert list(tmp_path.iterdir())==[]
    def timeout(*a,**k):raise module.subprocess.TimeoutExpired('fixed worker',20)
    monkeypatch.setattr(module.subprocess,'run',timeout)
    with pytest.raises(VoiceError,match='timed out'):module.synthesize('Synthetic fixture')
    assert list(tmp_path.iterdir())==[]
