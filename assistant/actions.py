"""Deterministic, separately confirmed Windows actions. No shell interpretation."""
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlencode
import os, re, subprocess, webbrowser, ctypes, time
from .commands import normalize, VoiceError

@dataclass(frozen=True)
class Action:
    kind:str
    target:str
    label:str
    foreground:int=0

def installed_apps():
    root=Path(os.environ.get('SystemRoot',r'C:\Windows'))
    local=Path(os.environ.get('LOCALAPPDATA',str(Path.home()/'AppData/Local')))
    pf=Path(os.environ.get('ProgramFiles',r'C:\Program Files'))
    pf86=Path(os.environ.get('ProgramFiles(x86)',r'C:\Program Files (x86)'))
    candidates={'calculator':[root/'System32/calc.exe'],'notepad':[root/'System32/notepad.exe'],'explorer':[root/'explorer.exe'],
      'chrome':[pf/'Google/Chrome/Application/chrome.exe',pf86/'Google/Chrome/Application/chrome.exe',local/'Google/Chrome/Application/chrome.exe'],
      'edge':[pf86/'Microsoft/Edge/Application/msedge.exe',pf/'Microsoft/Edge/Application/msedge.exe'],
      'vscode':[local/'Programs/Microsoft VS Code/Code.exe',pf/'Microsoft VS Code/Code.exe']}
    return {k:next((str(p) for p in v if p.is_file()),None) if os.name=='nt' else None for k,v in candidates.items()}

def foreground():
    if os.name!='nt':return 0,None
    from ctypes import wintypes
    user=ctypes.windll.user32;user.GetForegroundWindow.restype=wintypes.HWND
    hwnd=user.GetForegroundWindow();pid=wintypes.DWORD()
    user.GetWindowThreadProcessId.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.DWORD)]
    user.GetWindowThreadProcessId(hwnd,ctypes.byref(pid))
    try:
        import psutil
        name=psutil.Process(pid.value).name().lower()
    except Exception:return 0,None
    return int(hwnd or 0),name

INPUT_APPS={'notepad.exe','code.exe','chrome.exe','msedge.exe'}
BROWSER_APPS={'chrome.exe','msedge.exe'}

def prepare(text):
    c=normalize(text)
    # Refuse negation and multiple instructions, including embedded search/typing instructions.
    if re.search(r"\b(?:not|don't|dont|never|without|instead|except)\b|[;&|\n\r]",c):return None
    site=re.fullmatch(r'open (google|youtube|github)(?: and search for ([a-z0-9 ,.?+_-]{1,120}))?',c)
    if site and site[2] and re.search(r'\b(?:and|then|also)\b',site[2]):return None
    if site:return Action('website',site[1]+'|'+(site[2] or ''),'Open '+site[1]+(' and search for '+site[2] if site[2] else ''))
    if re.search(r'\b(?:and|then|also)\b',c):return None
    c={'restart my laptop':'restart computer','shut down my laptop':'shutdown computer','shutdown my laptop':'shutdown computer','lock my laptop':'lock computer'}.get(c,c)
    m=re.fullmatch(r'(?:please )?(?:open|launch|start) (?:the )?(calculator|notepad|note pad|note pads|explorer|chrome|edge|vscode|visual studio code)(?: please)?',c)
    if m:
        app={'visual studio code':'vscode','note pad':'notepad','note pads':'notepad'}.get(m[1],m[1])
        if not installed_apps().get(app):raise VoiceError('This allowlisted app is not installed in a recognized location.')
        return Action('launch',app,'Open '+app)
    m=re.fullmatch(r'close (calculator|notepad|explorer|chrome|edge|vscode)',c)
    if m:return Action('close',m[1],'Ask this session’s launched '+m[1]+' window to close (unsaved-work prompts may appear)')
    m=re.fullmatch(r'(?:search(?: the web| google)? for|web search for) (.{1,200})',c)
    if m:return Action('web_search',m[1],'Send this query to Google in the default browser: '+m[1])
    m=re.fullmatch(r'(?:set (?:a )?)?timer (?:for )?(\d{1,4}) (seconds?|minutes?)(?: (?:called|named) ([a-z0-9 ]{1,40}))?',c)
    if m:
        seconds=int(m[1])*(60 if m[2].startswith('minute') else 1)
        if not 1<=seconds<=86400:raise VoiceError('Timer must be 1 second to 24 hours.')
        return Action('timer',str(seconds)+'|'+(m[3] or 'Timer'),'Start a '+str(seconds)+' second session timer')
    fixed={'volume up':('key','volume_up'),'volume down':('key','volume_down'),'mute volume':('key','mute'),'play pause':('key','play_pause'),'next track':('key','next_track'),'previous track':('key','previous_track'),
      'scroll up':('scroll','up'),'scroll down':('scroll','down'),'new tab':('browser','new_tab'),'close tab':('browser','close_tab'),'next tab':('browser','next_tab'),'previous tab':('browser','previous_tab'),'refresh page':('browser','refresh'),'go back':('browser','back'),'go forward':('browser','forward'),
      'lock computer':('power','lock'),'restart computer':('power','restart'),'shutdown computer':('power','shutdown'),'shut down computer':('power','shutdown')}
    if c in fixed:
        kind,target=fixed[c];hwnd=0
        if kind in ('scroll','browser'):
            hwnd,name=foreground()
            if name not in (BROWSER_APPS if kind=='browser' else INPUT_APPS):raise VoiceError('Focus an allowlisted app first; no input was sent.')
        return Action(kind,target,c.capitalize(),hwnd)
    m=re.fullmatch(r'type (.{1,200})',text.strip(),re.I)
    if m:
        hwnd,name=foreground()
        if name not in {'notepad.exe','code.exe'}:raise VoiceError('Typing is limited to foreground Notepad or VS Code. Focus it first.')
        if any(ord(ch)<32 for ch in m[1]):raise VoiceError('Typing control characters is not supported.')
        return Action('type',m[1],'Type these literal characters into the current editor: '+m[1],hwnd)
    return None

def key(vk):
    user=ctypes.windll.user32
    user.keybd_event(vk,0,0,0);user.keybd_event(vk,0,2,0)

def execute(action,session):
    if action.kind=='timer':
        seconds,label=action.target.split('|',1)
        if len(session.timers)>=20:raise VoiceError('At most 20 timers per session.')
        session.timers.append(dict(id=os.urandom(8).hex(),label=label,deadline=time.monotonic()+int(seconds)))
        return 'Session timer started. It exists only while this local session remains active.'
    if action.kind=='website':
        site,query=action.target.split('|',1)
        urls={'google':'https://www.google.com/','youtube':'https://www.youtube.com/','github':'https://github.com/'}
        if site not in urls:raise VoiceError('Website is not allowlisted.')
        url=urls[site]
        if query:url += {'google':'search?','youtube':'results?','github':'search?'}[site]+urlencode({('search_query' if site=='youtube' else 'q'):query})
        if not webbrowser.open(url,new=2):raise VoiceError('Default browser did not accept the website request.')
        return 'Default browser accepted the confirmed website request. External content is not verified.'
    if action.kind=='web_search':
        if not webbrowser.open('https://www.google.com/search?'+urlencode({'q':action.target}),new=2):raise VoiceError('Default browser did not accept the request.')
        return 'Default browser accepted the confirmed search request. Results are external.'
    if os.name!='nt':raise VoiceError('This action requires native Windows.')
    if action.kind=='launch':
        path=installed_apps().get(action.target)
        if not path:raise VoiceError('Allowlisted application unavailable.')
        process=subprocess.Popen([path],shell=False)
        session.launched.setdefault(action.target,[]).append(process)
        return 'Windows accepted the launch request. Window visibility is not independently verified.'
    if action.kind=='close':
        processes=[p for p in session.launched.get(action.target,[]) if p.poll() is None]
        if not processes:raise VoiceError('No live process launched by this session is available to close.')
        pids={p.pid for p in processes};user=ctypes.windll.user32
        from ctypes import wintypes
        user.GetWindowThreadProcessId.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.DWORD)]
        user.IsWindowVisible.argtypes=[wintypes.HWND]
        user.PostMessageW.argtypes=[wintypes.HWND,wintypes.UINT,wintypes.WPARAM,wintypes.LPARAM]
        callback=ctypes.WINFUNCTYPE(wintypes.BOOL,wintypes.HWND,wintypes.LPARAM)
        closed=[]
        def visitor(hwnd,_):
            pid=wintypes.DWORD();user.GetWindowThreadProcessId(hwnd,ctypes.byref(pid))
            if pid.value in pids and user.IsWindowVisible(hwnd):
                user.PostMessageW(hwnd,0x0010,0,0);closed.append(int(hwnd))
            return True
        user.EnumWindows(callback(visitor),0)
        if not closed:raise VoiceError('No owned visible window found; no process was killed.')
        return 'Close requested only for this session’s launched windows. Unsaved-work prompts may remain; no force kill.'
    if action.kind in ('type','browser','scroll'):
        hwnd,name=foreground();allowed={'notepad.exe','code.exe'} if action.kind=='type' else BROWSER_APPS if action.kind=='browser' else INPUT_APPS
        if hwnd!=action.foreground or name not in allowed:raise VoiceError('Foreground app changed since preparation; nothing was sent. Prepare again.')
    if action.kind=='key':
        keys={'volume_up':0xAF,'volume_down':0xAE,'mute':0xAD,'play_pause':0xB3,'next_track':0xB0,'previous_track':0xB1}
        key(keys[action.target])
    elif action.kind=='scroll':ctypes.windll.user32.mouse_event(0x0800,0,0,120 if action.target=='up' else ctypes.c_uint32(-120).value,0)
    elif action.kind=='browser':
        user=ctypes.windll.user32
        if action.target in ('back','forward'):
            user.keybd_event(0x12,0,0,0)
            try:key(0x25 if action.target=='back' else 0x27)
            finally:user.keybd_event(0x12,0,2,0)
        elif action.target=='refresh':key(0x74)
        else:
            user.keybd_event(0x11,0,0,0)
            if action.target=='previous_tab':user.keybd_event(0x10,0,0,0)
            try:key({'new_tab':0x54,'close_tab':0x57,'next_tab':0x09,'previous_tab':0x09}[action.target])
            finally:
                user.keybd_event(0x10,0,2,0);user.keybd_event(0x11,0,2,0)
    elif action.kind=='type':
        from ctypes import wintypes
        class Keyboard(ctypes.Structure):
            _fields_=[('vk',wintypes.WORD),('scan',wintypes.WORD),('flags',wintypes.DWORD),('time',wintypes.DWORD),('extra',ctypes.c_size_t)]
        class Mouse(ctypes.Structure):
            _fields_=[('dx',wintypes.LONG),('dy',wintypes.LONG),('data',wintypes.DWORD),('flags',wintypes.DWORD),('time',wintypes.DWORD),('extra',ctypes.c_size_t)]
        class Hardware(ctypes.Structure):
            _fields_=[('message',wintypes.DWORD),('low',wintypes.WORD),('high',wintypes.WORD)]
        class Union(ctypes.Union):
            _fields_=[('keyboard',Keyboard),('mouse',Mouse),('hardware',Hardware)]
        class Input(ctypes.Structure):
            _fields_=[('type',wintypes.DWORD),('data',Union)]
        user=ctypes.windll.user32
        user.SendInput.argtypes=[wintypes.UINT,ctypes.POINTER(Input),ctypes.c_int]
        user.SendInput.restype=wintypes.UINT
        encoded=action.target.encode('utf-16-le')
        for offset in range(0,len(encoded),2):
            hwnd,name=foreground()
            if hwnd!=action.foreground or name not in {'notepad.exe','code.exe'}:raise VoiceError('Focus changed; remaining typing was stopped.')
            unit=int.from_bytes(encoded[offset:offset+2],'little');events=(Input*2)()
            events[0].type=events[1].type=1
            events[0].data.keyboard=Keyboard(0,unit,0x0004,0,0)
            events[1].data.keyboard=Keyboard(0,unit,0x0004|0x0002,0,0)
            if user.SendInput(2,events,ctypes.sizeof(Input))!=2:raise VoiceError('Windows refused typing; some preceding characters may have been entered.')
    elif action.kind=='power':
        if action.target=='lock':
            if not ctypes.windll.user32.LockWorkStation():raise VoiceError('Windows refused the lock request.')
        else:
            root=Path(os.environ.get('SystemRoot',r'C:\Windows'))
            subprocess.Popen([str(root/'System32/shutdown.exe'),'/r' if action.target=='restart' else '/s','/t','0'],shell=False)
        return 'Confirmed Windows power request submitted. Hardware behavior has not been independently verified.'
    else:raise VoiceError('Unknown action; nothing executed.')
    return 'Confirmed input request sent to Windows. Physical effect has not been independently verified.'
