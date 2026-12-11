from io import BytesIO
from pathlib import Path
import json,subprocess,sys,tempfile,wave
import numpy as np
from .commands import VoiceError
from .storage import private_home

def validate_wav(payload):
    if not payload or len(payload)>5*1024*1024:raise VoiceError('Use nonempty PCM WAV audio up to5MB and15seconds.')
    try:
        with wave.open(BytesIO(payload),'rb') as audio:
            if audio.getsampwidth()!=2 or audio.getnchannels() not in (1,2) or not 8000<=audio.getframerate()<=48000 or audio.getcomptype()!='NONE':raise VoiceError('Use16-bit PCM mono/stereo WAV at8–48kHz.')
            duration=audio.getnframes()/audio.getframerate()
            if not .2<=duration<=15:raise VoiceError('Audio duration must be0.2–15seconds; recordings are not silently truncated.')
            frames=audio.readframes(audio.getnframes())
            if len(frames)!=audio.getnframes()*audio.getnchannels()*audio.getsampwidth():raise VoiceError('WAV data is truncated; no transcript or command generated.')
    except (wave.Error,EOFError) as error:raise VoiceError('Invalid WAV audio.') from error
    samples=np.frombuffer(frames,dtype='<i2')
    if not samples.size or np.max(np.abs(samples.astype(np.int32)))<10:raise VoiceError('Audio is silent or too quiet. No transcript was invented and no action executed.')
    return duration

def transcribe(payload):
    validate_wav(payload)
    try:import speech_recognition as sr
    except ImportError as error:raise VoiceError('Offline speech library unavailable; install this project’s tested requirements. No cloud fallback.') from error
    recognizer=sr.Recognizer()
    try:
        with sr.AudioFile(BytesIO(payload)) as source:data=recognizer.record(source)
        text=recognizer.recognize_sphinx(data,language='en-US').strip()
    except sr.UnknownValueError as error:raise VoiceError('Offline recognizer could not understand the speech. Review the recording or type the command; nothing was executed.') from error
    except (sr.RequestError,ImportError,RuntimeError) as error:raise VoiceError('Offline PocketSphinx/model is unavailable. No cloud fallback or fabricated transcript.') from error
    if not text:raise VoiceError('No intelligible transcript. No action executed.')
    if len(text)>300:raise VoiceError('Transcript exceeds the supported command length. Record a shorter request.')
    return text

def synthesize(text):
    if not isinstance(text,str) or not 1<=len(text)<=600:raise VoiceError('Speak a response of1–600characters.')
    path=None
    try:
        with tempfile.NamedTemporaryFile(prefix='tts-owned-',suffix='.wav',dir=private_home(),delete=False) as file:path=Path(file.name)
        result=subprocess.run([sys.executable,'-m','assistant.tts_worker','--output',str(path)],cwd=Path(__file__).resolve().parents[1],input=json.dumps({'text':text}).encode(),capture_output=True,timeout=20)
        if result.returncode or not path.is_file() or not 100<=path.stat().st_size<=10*1024*1024:raise VoiceError('Local speech synthesis unavailable. Verify an installed Windows voice; no audio was fabricated.')
        payload=path.read_bytes()
        with wave.open(BytesIO(payload),'rb') as audio:
            if audio.getnframes()==0:raise VoiceError('Speech engine produced no playable audio.')
        return payload
    except subprocess.TimeoutExpired as error:raise VoiceError('Local speech synthesis timed out after20seconds. No audio was substituted.') from error
    except (OSError,RuntimeError,wave.Error) as error:raise VoiceError('Private audio storage or installed speech voice unavailable; no audio was substituted.') from error
    finally:
        if path is not None:path.unlink(missing_ok=True)
