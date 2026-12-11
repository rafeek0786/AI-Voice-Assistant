"""Fixed local speech worker. Text arrives on stdin, never in process arguments."""
from pathlib import Path
import argparse,json,sys
from .storage import private_home

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
    path=args.output.resolve()
    if path.parent!=private_home().resolve() or not path.name.startswith('tts-owned-') or path.suffix!='.wav':raise ValueError('Unrecognized owned output path.')
    data=json.loads(sys.stdin.buffer.read(5000));text=data['text']
    if not isinstance(text,str) or not 1<=len(text)<=600:raise ValueError('Unsupported response length.')
    import pyttsx3
    engine=pyttsx3.init()
    try:engine.setProperty('rate',165);engine.save_to_file(text,str(path));engine.runAndWait()
    finally:engine.stop()
    print(json.dumps({'status':'speech_worker_finished'}))

if __name__=='__main__':
    try:main()
    except Exception:print(json.dumps({'status':'speech_worker_unavailable'}));raise SystemExit(1)
