"""Download pinned public Kokoro assets into verified private storage, never Git."""
from pathlib import Path
import hashlib, os, sys, urllib.request, argparse, uuid
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from assistant.storage import private_home
ASSETS={
 'kokoro-v1.0.int8.onnx':(114119327,'ae315a79b623f244700e4afb9246c46a26066782e049ba174bf3ba433970ee9c'),
 'voices-v1.0.bin':(28214398,'bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d')}
BASE='https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1/'
def verify(path,size,digest):
 if not path.is_file() or path.stat().st_size!=size:return False
 h=hashlib.sha256()
 with path.open('rb') as f:
  for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
 return h.hexdigest()==digest
def setup(directory,repair=False):
 directory=Path(directory);directory.mkdir(exist_ok=True)
 for name,(size,digest) in ASSETS.items():
  target=directory/name
  if target.exists():
   if not verify(target,size,digest):raise SystemExit('Existing voice asset mismatches pinned content; retained without overwrite.')
   print(name+': verified existing');continue
  partial=directory/(name+'.download')
  if partial.exists():
   if verify(partial,size,digest):
    os.replace(partial,target);print(name+': verified completed download recovered');continue
   if not repair:raise SystemExit('Previous incomplete download retained. Inspect it; use --repair-incomplete to preserve it and fetch a fresh verified copy.')
   partial.rename(directory/(name+'.incomplete-'+uuid.uuid4().hex));print(name+': incomplete copy preserved; downloading fresh verified asset')
  try:
   req=urllib.request.Request(BASE+name,headers={'User-Agent':'Jarvis-local-voice-setup'})
   with urllib.request.urlopen(req,timeout=60) as response,partial.open('xb') as out:
    count=0
    while chunk:=response.read(1024*1024):
     count+=len(chunk)
     if count>size:raise RuntimeError('Voice asset exceeds pinned size.')
     out.write(chunk)
    out.flush();os.fsync(out.fileno())
   if not verify(partial,size,digest):raise RuntimeError('Voice asset digest mismatch; incomplete file retained.')
   os.replace(partial,target);print(name+': downloaded and SHA-256 verified')
  except Exception:raise SystemExit('Voice download failed. Existing files retained; no unverified model loaded.')
 print('British male voice assets ready. Apache-2.0 weights; MIT ONNX wrapper. No actor impersonation.')
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--repair-incomplete',action='store_true');a=parser.parse_args()
 directory=private_home()/'models';directory.mkdir(exist_ok=True)
 lock=directory/'.voice-setup.lock'
 try:
  with lock.open('x',encoding='utf-8') as f:f.write(str(os.getpid()))
 except FileExistsError:raise SystemExit('Another voice setup is active, or its lock remains after interruption. Inspect the saved PID before retrying; no files changed.')
 try:setup(directory,a.repair_incomplete)
 finally:lock.unlink()
if __name__=='__main__':main()
