"""Actual private model checks; invoked sequentially by setup_assistant."""
from pathlib import Path
import sys,os,time,wave,io,json
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from assistant.storage import private_home

def main():
 private_home()
 import psutil
 if sys.argv[1:]==['model']:
  from assistant import local_llm
  try:
   started=time.perf_counter();answer,reason=local_llm.answer('What is a primary key in SQL?')
   if not answer:raise RuntimeError(reason)
   print(json.dumps({'check':'actual_private_local_model','model':local_llm.status()['model'],'seconds':round(time.perf_counter()-started,3),'answer':answer,'rss_mib':round(psutil.Process().memory_info().rss/1024**2,2)}),flush=True)
  finally:local_llm.close()
 elif sys.argv[1:] in (['voice'],['voice','--play-audio']):
  from assistant import neuraltts,listening
  class Options:play_audio='--play-audio' in sys.argv
  args=Options()
  try:
   started=time.perf_counter();audio=neuraltts.synthesize('Hello. I am ready to help.','bm_george',1.0)
   with wave.open(io.BytesIO(audio),'rb') as wav:duration=wav.getnframes()/wav.getframerate()
   neuraltts.shutdown() # release voice model before loading the recognizer
   transcript=listening.transcribe(audio,'command')
   print(json.dumps({'check':'actual_private_voice_and_recognition','engine':neuraltts.status()['engine'],'seconds':round(time.perf_counter()-started,3),'audio_seconds':round(duration,3),'recognized_text':transcript['text'],'microphone_tested':False}),flush=True)
   if args.play_audio:
    if os.name!='nt':raise RuntimeError('Operator playback check supports Windows.')
    import winsound
    winsound.PlaySound(audio,winsound.SND_MEMORY)
    print('Fixed British-voice sample sent to the current Windows output device. Report whether you heard it; volume/mute settings were not changed.',flush=True)
  finally:neuraltts.shutdown()
 else:raise RuntimeError('Unsupported verification phase.')
if __name__=='__main__':
 try:main()
 except Exception as error:print('Verification stopped: '+str(error),file=sys.stderr);raise SystemExit(1)
