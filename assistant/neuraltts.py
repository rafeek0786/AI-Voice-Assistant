"""Bounded offline speech; model files are never loaded from unverified storage."""
from io import BytesIO
from pathlib import Path
import hashlib,json,math,subprocess,sys,wave,time,threading
from collections import OrderedDict
_CACHE=OrderedDict()
_CACHE_LOCK=threading.Lock()
_CACHE_LIMIT=8*1024*1024
from .commands import VoiceError
from .storage import private_home
VOICES={'bm_george':'George · British male','bm_lewis':'Lewis · British male','system':'Installed Windows voice (fallback)'}
ASSETS={'kokoro-v1.0.int8.onnx':(114119327,'ae315a79b623f244700e4afb9246c46a26066782e049ba174bf3ba433970ee9c'),'voices-v1.0.bin':(28214398,'bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d')}
FAST_ASSET=('kokoro-v1.0.onnx',325505369,'beb0d1848dee9a49da392cc3df26958d46cfa35d321edf434f52949153f0df3a')

def model_directory():return private_home()/'models'

def selected_model(directory):
 fast=Path(directory)/FAST_ASSET[0]
 return fast if fast.is_file() else Path(directory)/'kokoro-v1.0.int8.onnx'
def verify_models(directory):
 assets=dict(ASSETS)
 if (Path(directory)/FAST_ASSET[0]).exists():
  assets.pop('kokoro-v1.0.int8.onnx',None)
  assets[FAST_ASSET[0]]=FAST_ASSET[1:]
 for name,(size,digest) in assets.items():
  path=directory/name
  if not path.is_file() or path.stat().st_size!=size:raise VoiceError('Pinned British voice assets unavailable. Run scripts/setup_voice.py in a normal local terminal.')
  h=hashlib.sha256()
  with path.open('rb') as f:
   for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
  if h.hexdigest()!=digest:raise VoiceError('Voice asset integrity failed; no unverified model was loaded.')
def status():
 from .neuraltts_pool import status as pool_status
 result={**pool_status(),'engine':'Kokoro ONNX int8 CPU','voices':VOICES,'default':'bm_george','ready':False,'fallback':'system','license':'Apache-2.0 model; MIT wrapper','actor_voice':False}
 try:
  d=model_directory();result['ready']=all((d/n).is_file() and (d/n).stat().st_size==s for n,(s,_) in ASSETS.items())
  fast=d/FAST_ASSET[0]
  if fast.exists():
   result['ready']=result['ready'] and fast.is_file() and fast.stat().st_size==FAST_ASSET[1]
   result['engine']='Kokoro ONNX fp32 CPU'
  result['detail']='Assets present; SHA-256 is verified before every synthesis.' if result['ready'] else 'Run scripts/setup_voice.py once for offline British speech.'
 except (OSError,RuntimeError,subprocess.SubprocessError):result['detail']='Private speech storage cannot be verified. Use the supported setup in a normal local terminal.'
 return result
def synthesize(text,voice='bm_george',speed=1.0):
 if not isinstance(text,str) or not 1<=len(text.strip())<=600:raise VoiceError('Speak 1–600 characters; long answers remain available as text.')
 if voice not in VOICES or isinstance(speed,bool) or not isinstance(speed,(int,float)) or not math.isfinite(speed) or not .75<=speed<=1.3:raise VoiceError('Choose a supported voice and speed 0.75–1.30.')
 if voice=='system':
  from .audio import synthesize as system_speech
  return system_speech(text)
 try:
  directory=model_directory();verify_models(directory)
  import psutil
  if psutil.virtual_memory().available<750*1024**2:
   from .local_llm import release_if_idle
   release_if_idle()
  if psutil.virtual_memory().available<750*1024**2:raise VoiceError('Insufficient available RAM for neural speech. Select the installed system fallback voice.')
  from .commands import FAQ
  common=text in set(FAQ.values())|{'At your service, sir.','How may I assist you today?','Ready.','Hello! What would you like to talk about?','I am here and ready to chat. How are you?'}
  key=(text,voice,speed,selected_model(directory).name)
  if common:
   with _CACHE_LOCK:
    for expired in [k for k,v in _CACHE.items() if time.monotonic()-v[0]>90]:_CACHE.pop(expired,None)
    if key in _CACHE:
     value=_CACHE.pop(key);_CACHE[key]=value;return value[1]
  from .neuraltts_pool import synthesize as pooled_speech
  payload=pooled_speech(text,voice,speed,directory=directory)
  if not 100<=len(payload)<=10*1024**2:raise VoiceError('Speech output exceeded its bounded audio limit.')
  with wave.open(BytesIO(payload),'rb') as audio:
   if audio.getnchannels()!=1 or audio.getsampwidth()!=2 or audio.getnframes()==0:raise VoiceError('Neural engine returned invalid audio.')
  if common and len(payload)<=_CACHE_LIMIT:
   with _CACHE_LOCK:
    _CACHE[key]=(time.monotonic(),payload)
    while len(_CACHE)>8 or sum(len(v[1]) for v in _CACHE.values())>_CACHE_LIMIT:_CACHE.popitem(last=False)
  return payload
 except subprocess.TimeoutExpired as error:raise VoiceError('Neural speech timed out at 60 seconds; worker stopped and no audio substituted.') from error
 except (OSError,RuntimeError,wave.Error) as error:raise VoiceError('Private storage or neural speech runtime unavailable. Typed answers remain usable.') from error

def preload():
 """Optional background initialization; same fail-closed storage and memory gate."""
 try:
  directory=model_directory();verify_models(directory)
  import psutil
  if psutil.virtual_memory().available<750*1024**2:return False
  from .neuraltts_pool import preload as warm
  return warm(directory)
 except (OSError,RuntimeError,VoiceError,subprocess.SubprocessError):return False

def shutdown():
 with _CACHE_LOCK:_CACHE.clear()
 from .neuraltts_pool import shutdown as close
 close()
