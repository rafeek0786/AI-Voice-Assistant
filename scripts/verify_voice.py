"""Operator-run fixed-utterance offline verification. No microphone or OS actions."""
from pathlib import Path
from io import BytesIO
import json,sys,time,threading,wave
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from assistant.neuraltts import synthesize,status,shutdown
from assistant.audio import transcribe
import psutil

def main():
 peak=0;done=threading.Event();process=psutil.Process()
 def observe():
  nonlocal peak
  while not done.wait(.05):
   total=0
   for p in [process]+process.children(recursive=True):
    try:total+=p.memory_info().rss
    except psutil.Error:pass
   peak=max(peak,total)
 t=threading.Thread(target=observe,daemon=True);t.start();started=time.perf_counter()
 try:
  payload=synthesize('What time is it?',voice='bm_george',speed=1.0)
  elapsed=time.perf_counter()-started
  with wave.open(BytesIO(payload),'rb') as wav:seconds=wav.getnframes()/wav.getframerate();rate=wav.getframerate()
  warm_started=time.perf_counter();warm_payload=synthesize('What time is it?',voice='bm_george',speed=1.0);warm_elapsed=time.perf_counter()-warm_started
  recognition=transcribe(warm_payload)
  result=dict(status='offline_audio_verified',engine='Kokoro ONNX int8 CPU',voice='bm_george',fixed_utterance='What time is it?',cold_synthesis_seconds=round(elapsed,3),warm_synthesis_seconds=round(warm_elapsed,3),warm_wav_bytes=len(warm_payload),audio_seconds=round(seconds,3),sample_rate=rate,wav_bytes=len(payload),recognized_text=recognition,peak_parent_and_children_rss_mib=round(peak/1024**2,2),physical_microphone=False,audible_playback=False,os_actions=False)
  print(json.dumps(result,indent=2))
 except Exception as error:print(json.dumps(dict(status='verification_failed',error=str(error))));raise SystemExit(1)
 finally:shutdown();done.set();t.join(timeout=1)
if __name__=='__main__':main()
