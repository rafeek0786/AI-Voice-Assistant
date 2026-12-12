"""Install only pinned public local assets through the existing private-storage guard."""
from pathlib import Path
import argparse,hashlib,json,os,shutil,sys,urllib.request,uuid
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from assistant.storage import private_home
from assistant.local_llm import MODEL_FILE,MODEL_SIZE,MODEL_SHA256,MODEL_REVISION
from assistant.neuraltts import ASSETS,FAST_ASSET

def verified(path,size,digest):
 if path.is_symlink() or not path.is_file() or path.stat().st_size!=size:return False
 h=hashlib.sha256()
 with path.open('rb') as source:
  for chunk in iter(lambda:source.read(1024*1024),b''):h.update(chunk)
 return h.hexdigest()==digest

def install(directory,name,size,digest,url,cache=None):
 target=directory/name
 if target.exists():
  if not verified(target,size,digest):raise RuntimeError('Existing '+name+' mismatches its pin; retained without overwrite.')
  print(name+': verified existing',flush=True);return
 partial=directory/(name+'.download')
 if partial.exists():raise RuntimeError('Previous incomplete '+name+' retained. Inspect it before retrying.')
 cached=cache/name if cache else None
 if cached is not None and cached.exists():
  if not verified(cached,size,digest):raise RuntimeError('Public cache pin mismatch; no unverified asset installed.')
  with cached.open('rb') as source,partial.open('xb') as output:
   shutil.copyfileobj(source,output,1024*1024);output.flush();os.fsync(output.fileno())
 else:
  request=urllib.request.Request(url,headers={'User-Agent':'Jarvis-private-local-setup'})
  count=0
  with urllib.request.urlopen(request,timeout=60) as source,partial.open('xb') as output:
   while chunk:=source.read(1024*1024):
    count+=len(chunk)
    if count>size:raise RuntimeError('Asset exceeds its pinned size; partial retained.')
    output.write(chunk)
   output.flush();os.fsync(output.fileno())
 if not verified(partial,size,digest):raise RuntimeError('Downloaded asset pin mismatch; partial retained.')
 if target.exists():raise RuntimeError('Target appeared during setup; all copies retained.')
 partial.rename(target);print(name+': installed and SHA-256 verified',flush=True)

def verify(play_audio=False):
 import subprocess
 script=Path(__file__).with_name('verify_assistant_phase.py')
 for phase in ('model','voice'):
  command=[sys.executable,str(script),phase]
  if phase=='voice' and play_audio:command.append('--play-audio')
  result=subprocess.run(command,timeout=180,check=False)
  if result.returncode:raise RuntimeError(phase+' verification failed; later phases were not started. No assets reinstalled.')
 print('Actual model, speech and recognition verification finished. Physical microphone remains untested.',flush=True)

def main():
 parser=argparse.ArgumentParser();parser.add_argument('--model-cache',type=Path);parser.add_argument('--compact-voice',action='store_true');parser.add_argument('--verify',action='store_true');parser.add_argument('--verify-only',action='store_true');parser.add_argument('--play-audio',action='store_true');args=parser.parse_args()
 if args.verify_only:
  private_home() # unchanged fail-closed guard before any child starts
  verify(args.play_audio)
  return
 directory=private_home()/'models';directory.mkdir(exist_ok=True)
 lock=directory/'.voice-setup.lock'
 try:
  with lock.open('x',encoding='utf-8') as out:out.write(str(os.getpid()))
 except FileExistsError:raise SystemExit('Another setup is active or a previous lock remains. Inspect its PID; no changes made.')
 try:
  base='https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1/'
  for name,(size,digest) in ASSETS.items():install(directory,name,size,digest,base+name,args.model_cache)
  if not args.compact_voice:
   name,size,digest=FAST_ASSET;install(directory,name,size,digest,base+name,args.model_cache)
  url='https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/'+MODEL_REVISION+'/'+MODEL_FILE
  install(directory,MODEL_FILE,MODEL_SIZE,MODEL_SHA256,url,args.model_cache)
  print('Private voice and local conversation assets ready. No accounts, models from other projects or permissions changed.',flush=True)
 finally:lock.unlink()
 if args.verify:
  verify(args.play_audio)
 print('Setup and requested verification finished.',flush=True)
if __name__=='__main__':
 try:main()
 except Exception as error:print('Setup/verification stopped: '+str(error),file=sys.stderr);raise SystemExit(1)
