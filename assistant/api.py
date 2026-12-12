"""Loopback-only JARVIS adapter. Conversations, confirmations and timers live in RAM."""
from __future__ import annotations
import asyncio, csv, io, ipaddress, json, secrets, threading, time
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from starlette.formparsers import MultiPartParser, MultiPartException
from starlette.datastructures import UploadFile
from . import actions, intelligence
from .commands import VoiceError, normalize
MAX_BYTES=5*1024*1024
MAX_REQUEST=MAX_BYTES+256*1024
COOKIE='jarvis_session'
WORKER=threading.Lock()
SPEECH_WORKER=threading.Lock()
class BodyTooLarge(Exception):pass

class LocalBoundary:
    def __init__(self,app):self.app=app
    async def __call__(self,scope,receive,send):
        if scope['type'] not in ('http','websocket'):return await self.app(scope,receive,send)
        if scope['type']=='websocket':return await send({'type':'websocket.close','code':1008})
        pairs=scope['headers'];headers={k.decode('latin1').lower():v.decode('latin1') for k,v in pairs}
        host=headers.get('host','')
        try:
            parsed=urlsplit('http://'+host)
            valid=parsed.hostname in ('localhost','127.0.0.1','::1') and not parsed.path and not parsed.query and not parsed.fragment and parsed.username is None and parsed.password is None and (parsed.port is None or 1<=parsed.port<=65535)
            valid=valid and ipaddress.ip_address(scope.get('client',('',0))[0]).is_loopback
        except (ValueError,TypeError):valid=False
        error=None
        if sum(k.lower()==b'host' for k,v in pairs)!=1 or not valid:error='Loopback host and client required.'
        elif any(k.startswith('x-forwarded-') or k=='forwarded' for k in headers):error='Proxy headers are not trusted.'
        elif headers.get('origin') is not None and headers['origin']!=scope.get('scheme','http')+'://'+host:error='Same-origin requests only.'
        elif headers.get('sec-fetch-site')=='cross-site':error='Cross-site requests refused.'
        if error:return await JSONResponse({'detail':error},status_code=403)(scope,receive,send)
        try:
            length=int(headers.get('content-length','0'))
            if length<0:raise ValueError()
            if length>MAX_REQUEST:return await JSONResponse({'detail':'Request exceeds 5 MB plus bounded multipart overhead.'},status_code=413)(scope,receive,send)
        except ValueError:return await JSONResponse({'detail':'Invalid content length.'},status_code=400)(scope,receive,send)
        total=0;started=False
        async def bounded():
            nonlocal total
            event=await receive()
            if event['type']=='http.request':
                total+=len(event.get('body',b''))
                if total>MAX_REQUEST:raise BodyTooLarge()
            return event
        async def secured(event):
            nonlocal started
            if event['type']=='http.response.start':
                started=True
                extra=[(b'x-content-type-options',b'nosniff'),(b'x-frame-options',b'DENY'),(b'referrer-policy',b'no-referrer'),(b'content-security-policy',b"default-src 'self'; connect-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; media-src 'self' blob:; img-src 'self' data: blob:; font-src 'self'; base-uri 'none'; object-src 'none'; frame-ancestors 'none'; form-action 'self'")]
                if scope['path'].startswith('/api/'):extra.append((b'cache-control',b'no-store'))
                event={**event,'headers':list(event.get('headers',[]))+extra}
            await send(event)
        try:return await self.app(scope,bounded,secured)
        except BodyTooLarge:
            if not started:return await JSONResponse({'detail':'Request exceeds total upload bound.'},status_code=413)(scope,receive,secured)


class StrictBody(BaseModel):
    model_config=ConfigDict(extra='forbid',allow_inf_nan=False)
class MessageBody(StrictBody):
    text:str=Field(min_length=1,max_length=300)
    source:Literal['typed','offline_speech']='typed'
class ActionBody(StrictBody):
    id:str=Field(min_length=1,max_length=100)
class SpeechBody(StrictBody):
    text:str=Field(min_length=1,max_length=600)
    voice:str=Field(default='bm_george',min_length=1,max_length=40,pattern=r'^[a-zA-Z0-9_-]+$')
    speed:float=Field(default=1.0,ge=.75,le=1.3)

@dataclass
class Session:
    sid:str=field(default_factory=lambda:secrets.token_urlsafe(32))
    csrf:str=field(default_factory=lambda:secrets.token_urlsafe(32))
    touched:float=field(default_factory=time.monotonic)
    messages:list=field(default_factory=list)
    pending:dict=field(default_factory=dict)
    launched:dict=field(default_factory=dict)
    timers:list=field(default_factory=list)
    generation:int=0

class Sessions:
    def __init__(self,max_sessions,ttl):
        if not 1<=max_sessions<=4 or not 1<=ttl<=1800:raise ValueError('Use 1-4 sessions and TTL 1-1800 seconds.')
        self.sessions={};self.lock=threading.RLock();self.max_sessions=max_sessions;self.ttl=ttl
    def get(self,request,create=False):
        now=time.monotonic()
        for sid,s in list(self.sessions.items()):
            if now-s.touched>self.ttl:self.sessions.pop(sid)
        s=self.sessions.get(request.cookies.get(COOKIE))
        if s is None and create:
            if len(self.sessions)>=self.max_sessions:raise HTTPException(429,'Local session limit reached; wait for idle expiry.')
            s=Session();self.sessions[s.sid]=s
        if s is None:raise HTTPException(401,'Session expired; reload to start a local session.')
        if request.method not in ('GET','HEAD','OPTIONS') and not secrets.compare_digest(request.headers.get('x-csrf-token',''),s.csrf):raise HTTPException(403,'Missing or invalid CSRF token.')
        s.touched=now
        return s
    def active(self,s):
        if self.sessions.get(s.sid) is not s or time.monotonic()-s.touched>self.ttl:raise HTTPException(409,'Session expired during operation; result discarded.')

_VOICE_CACHE={'at':0,'value':None}
def voice_status():
    if time.monotonic()-_VOICE_CACHE['at']<10:return _VOICE_CACHE['value']
    try:
        from .neuraltts import status
        value=status()
        _VOICE_CACHE.update(at=time.monotonic(),value=value)
        return value
    except (ImportError,OSError,RuntimeError):return {'available':False,'engine':'unavailable','detail':'Local voice unavailable; no audio substituted.'}

def append_message(s,role,text,source='typed',intent=None):
    s.messages.append(dict(id=secrets.token_hex(8),role=role,text=text,source=source,intent=intent,at=datetime.now().astimezone().isoformat()))
    s.messages[:]=s.messages[-100:]

def payload(s):
    now=time.monotonic()
    s.pending={k:v for k,v in s.pending.items() if v['deadline']>now}
    return dict(csrf_token=s.csrf,messages=list(s.messages),system=intelligence.telemetry(),
        capabilities=dict(apps={k:bool(v) for k,v in actions.installed_apps().items()},confirmation_required=True,llm=intelligence.llm_status(),
            input_apps=['Notepad','VS Code','Chrome','Edge'],history_limit=100,confirmation_seconds=120),
        voice=voice_status(),pending_actions=[dict(id=k,kind=v['action'].kind,label=v['action'].label,expires_at=v['expires_at']) for k,v in s.pending.items()],
        timers=[dict(id=t['id'],label=t['label'],remaining_seconds=max(0,round(t['deadline']-now)),done=t['deadline']<=now) for t in s.timers],status='ready')

async def upload_wav(request):
    content=request.headers.get('content-type','').split(';',1)[0].strip().lower()
    if content in ('audio/wav','audio/x-wav','application/octet-stream'):
        raw=await request.body()
        if not raw or len(raw)>MAX_BYTES:raise HTTPException(413,'Use nonempty WAV up to 5 MB.')
        return raw
    if content!='multipart/form-data':raise HTTPException(415,'Use audio/wav or multipart/form-data with one file field.')
    parser=MultiPartParser(request.headers,request.stream(),max_files=1,max_fields=0,max_part_size=8192)
    parser.spool_max_size=MAX_REQUEST+1
    form=None
    try:
        form=await parser.parse();parts=list(form.multi_items())
        if len(parts)!=1 or parts[0][0]!='file' or not isinstance(parts[0][1],UploadFile):raise HTTPException(422,'Use exactly one file field.')
        raw=await parts[0][1].read(MAX_BYTES+1)
        if not raw or len(raw)>MAX_BYTES:raise HTTPException(413,'Use nonempty WAV up to 5 MB.')
        return raw
    except MultiPartException as e:raise HTTPException(422,'Invalid multipart fields.') from e
    except BaseException:
        for f in getattr(parser,'_files_to_close_on_error',[]):f.close()
        raise
    finally:
        if form is not None:await form.close()

def create_app(*,max_sessions=4,ttl=1800,frontend_dir=None):
    sessions=Sessions(max_sessions,ttl)
    @asynccontextmanager
    async def lifespan(app):
        from . import neuraltts
        warm_task=asyncio.create_task(asyncio.to_thread(neuraltts.preload))
        try:yield
        finally:
            await warm_task
            await asyncio.to_thread(neuraltts.shutdown)
            from . import local_llm
            await asyncio.to_thread(local_llm.close)
            with sessions.lock:sessions.sessions.clear()
    app=FastAPI(title='JARVIS local API',docs_url=None,redoc_url=None,openapi_url=None,lifespan=lifespan)
    app.state.sessions=sessions;app.add_middleware(LocalBoundary)
    @app.exception_handler(VoiceError)
    async def invalid(request,error):return JSONResponse({'detail':str(error)},status_code=422)
    @app.exception_handler(BodyTooLarge)
    async def oversized(request,error):return JSONResponse({'detail':'Request exceeds total upload bound.'},status_code=413)
    @app.get('/api/health')
    def health():return dict(status='ready',mode='loopback_only',storage='RAM only',voice=voice_status())
    @app.get('/api/state')
    def state(request:Request,response:Response):
        with sessions.lock:
            s=sessions.get(request,True);response.set_cookie(COOKIE,s.sid,httponly=True,samesite='strict',path='/api',max_age=ttl,secure=False)
            return payload(s)
    @app.post('/api/message')
    def message(body:MessageBody,request:Request):
        with sessions.lock:
            s=sessions.get(request);s.pending.clear();s.generation+=1;generation=s.generation;normalize(body.text)
        if not WORKER.acquire(False):raise HTTPException(409,'One local operation is already running.')
        try:
            action=actions.prepare(body.text)
            if action:reply=dict(text='Prepared: '+action.label+'. Nothing executed. Confirm the separate action card within 120 seconds.',intent='action_prepared')
            else:reply=intelligence.answer(body.text,s.messages,intelligence.telemetry())
            with sessions.lock:
                sessions.active(s)
                if s.generation!=generation:raise HTTPException(409,'A newer request superseded this result; prepare again.')
                if action:
                    if len(s.pending)>=10:raise HTTPException(409,'Cancel an existing action first; at most 10 pending actions.')
                    identifier=secrets.token_urlsafe(24)
                    s.pending[identifier]=dict(action=action,deadline=time.monotonic()+120,expires_at=time.time()+120)
                append_message(s,'user',body.text,body.source)
                append_message(s,'assistant',reply['text'],body.source,reply['intent'])
                return {**payload(s),'reply':reply}
        finally:WORKER.release()
    def action_change(body,request,confirm):
        with sessions.lock:
            s=sessions.get(request)
            item=s.pending.pop(body.id,None) # consume before execution, even when execution fails
            if item is None or item['deadline']<=time.monotonic():raise HTTPException(409,'Unknown, expired, cancelled or already used confirmation.')
            if confirm:
                if not WORKER.acquire(False):raise HTTPException(409,'Local operation busy; prepare the action again.')
                try:text=actions.execute(item['action'],s)
                finally:WORKER.release()
            else:text='Prepared action cancelled. Nothing executed.'
            reply=dict(text=text,intent='action_completed' if confirm else 'action_cancelled')
            append_message(s,'assistant',text,intent=reply['intent'])
            return {**payload(s),'reply':reply}
    @app.post('/api/action/confirm')
    def confirm(body:ActionBody,request:Request):return action_change(body,request,True)
    @app.post('/api/action/cancel')
    def cancel(body:ActionBody,request:Request):return action_change(body,request,False)
    @app.post('/api/transcribe')
    async def transcribe(request:Request):
        from . import listening
        with sessions.lock:
            s=sessions.get(request)
            mode=request.headers.get('x-recognition-mode','command')
            if mode not in listening.MODES:raise HTTPException(422,'Use wake, command, interrupt or confirmation recognition mode.')
            control=mode in ('wake','interrupt')
            if not control:s.generation+=1
            generation=s.generation
        try:
            raw=await upload_wav(request)
            # Recognition has its own serialized decoder; it remains available
            # while a reply or speech is being generated by the operation worker.
            result=await asyncio.to_thread(listening.transcribe,raw,mode)
            text=result['text']
            with sessions.lock:
                sessions.active(s)
                if not control:
                    if s.generation!=generation:raise HTTPException(409,'A newer request superseded this recording; transcript discarded.')
                    # Preserve only exact full-LM confirmation evidence for a
                    # separate endpoint; transcription never executes an action.
                    if not text or normalize(text) not in ('confirm','cancel'):s.pending.clear()
            return {**result,'source':'offline_speech','detail':'Review transcript before sending. Recognition does not execute actions.'}
        except BaseException:
            with sessions.lock:
                if not control and s.generation==generation:s.pending.clear()
            raise
    @app.post('/api/speech')
    def speech(body:SpeechBody,request:Request):
        with sessions.lock:s=sessions.get(request)
        if not SPEECH_WORKER.acquire(False):raise HTTPException(409,'One local operation is already running.')
        try:
            try:
                from .neuraltts import synthesize
                raw=synthesize(body.text,voice=body.voice,speed=body.speed)
            except (ImportError,OSError,RuntimeError) as e:raise HTTPException(503,'Local voice unavailable; no audio substituted.') from e
            with sessions.lock:sessions.active(s)
            return Response(raw,media_type='audio/wav')
        finally:SPEECH_WORKER.release()
    @app.get('/api/history.{kind}')
    def history(kind:str,request:Request):
        with sessions.lock:rows=list(sessions.get(request).messages)
        if kind=='json':data=json.dumps(dict(messages=rows,storage='current RAM session'),ensure_ascii=False);mime='application/json'
        elif kind=='csv':
            stream=io.StringIO();writer=csv.DictWriter(stream,fieldnames=['id','role','text','source','intent','at']);writer.writeheader()
            for row in rows:
                writer.writerow({k:(' '+v if isinstance(v,str) and v.startswith(('=','+','-','@','\t','\r')) else v) for k,v in row.items()})
            data=stream.getvalue();mime='text/csv'
        else:raise HTTPException(404,'Use CSV or JSON.')
        return Response(data,media_type=mime,headers={'Content-Disposition':f'attachment; filename="jarvis-history.{kind}"'})
    @app.delete('/api/session')
    def clear(request:Request,response:Response):
        with sessions.lock:s=sessions.get(request);sessions.sessions.pop(s.sid,None)
        response.delete_cookie(COOKIE,path='/api');return dict(status='cleared',detail='RAM conversation, timers and pending confirmations cleared. Launched apps are left open.')
    build=Path(frontend_dir) if frontend_dir else Path(__file__).resolve().parents[1]/'frontend'/'dist'
    if (build/'assets').is_dir():app.mount('/assets',StaticFiles(directory=build/'assets'),name='assets')
    @app.get('/{path:path}')
    def frontend(path:str):
        if path=='api' or path.startswith('api/') or '..' in Path(path).parts or '\\' in path:raise HTTPException(404,'Unknown path.')
        if not (build/'index.html').is_file():return JSONResponse({'detail':'Build the frontend first.'},status_code=503)
        candidate=(build/path).resolve()
        if build.resolve() in candidate.parents and candidate.is_file():return FileResponse(candidate)
        return FileResponse(build/'index.html',headers={'Cache-Control':'no-cache'})
    return app

app=create_app()
