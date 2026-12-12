"""Serve the compiled JARVIS workspace on loopback only."""
from pathlib import Path
import argparse,sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('--port',type=int,default=8605);a=parser.parse_args()
 if not 1024<=a.port<=65535:raise SystemExit('Use a valid unprivileged local port.')
 if not (ROOT/'frontend/dist/index.html').is_file():raise SystemExit('Build the frontend first: npm --prefix frontend run build')
 import uvicorn
 uvicorn.run('assistant.api:app',host='127.0.0.1',port=a.port,proxy_headers=False,access_log=False)
