from datetime import datetime
from dataclasses import dataclass,asdict
import os,re,subprocess,webbrowser
from pathlib import Path
from urllib.parse import urlencode

class VoiceError(ValueError):pass

FAQ={
 'what is artificial intelligence':'Artificial intelligence is the study and engineering of systems that perform tasks associated with intelligent behavior, such as perception, learning and reasoning.',
 'what is machine learning':'Machine learning fits patterns from data to support predictions or decisions. Evaluation on independent data is essential; training performance alone is not validation.',
 'what is python':'Python is a general-purpose programming language used for automation, web development, data analysis and machine learning.',
 'what is ram':'RAM is working memory used by active programs. It is different from persistent disk storage.',
 'what is a cpu':'The CPU executes program instructions. Its utilization describes current processing activity, not a guaranteed health score.',
 'what is customer churn':'Customer churn means customers ending a service relationship. Predictive scores need domain validation before business decisions.',
 'who are you':'I am a local offline voice-command assistant. My speech recognizer is PocketSphinx; my answers come from explicit command logic and a small offline FAQ, not a general-purpose language model.'}

@dataclass(frozen=True)
class Reply:
    text:str
    intent:str
    target:str|None=None
    confirmation_required:bool=False

def normalize(text):
    if not isinstance(text,str) or not 1<=len(text.strip())<=300 or any(ord(c)<32 for c in text):raise VoiceError('Use a nonempty command up to300characters, without control characters.')
    return re.sub(r'\s+',' ',text.strip()).rstrip('?.!').lower()

def respond(text,now=None):
    command=normalize(text);now=now or datetime.now().astimezone()
    if command in {'help','what can you do','show commands','hello','hi'}:
        return Reply('Ask the time or date, a supported offline FAQ, open Calculator or Notepad, or say “search for …”. App launches and web searches require a separate confirmation. I cannot execute arbitrary commands.','help')
    if command in {'what time is it','tell me the time','time','what is the time'}:return Reply('The local server time is '+now.strftime('%I:%M %p %Z')+'.','time')
    if command in {'what is the date','what is today\'s date','what day is it','date','tell me the date'}:return Reply('The local server date is '+now.strftime('%A, %d %B %Y')+'.','date')
    if command in FAQ:return Reply(FAQ[command],'offline_faq')
    match=re.fullmatch(r'(?:please )?(?:open|launch|start) (?:the )?(calculator|notepad)(?: please)?',command)
    if match:return Reply('Request prepared: open '+match[1].title()+'. Nothing has launched. Confirm explicitly below.','launch',match[1],True)
    match=re.fullmatch(r'(?:please )?(?:search(?: the web)? for|web search for) (.+)',command)
    if match:
        query=match[1].strip()
        if not 1<=len(query)<=200:raise VoiceError('Search query must be1–200characters.')
        return Reply('Web search prepared. Confirm to send this query to Google in your browser: '+query,'web_search',query,True)
    return Reply('I do not have a supported offline answer or action for that request. Type “help” for capabilities, or explicitly request a web search. No action was executed.','unsupported')

def execute(reply,confirmed=False):
    if confirmed is not True or not reply.confirmation_required:raise VoiceError('A separate explicit confirmation is required; no action executed.')
    if reply.intent=='launch' and reply.target in {'calculator','notepad'}:
        if os.name!='nt':raise VoiceError('This allowlisted application launcher supports native Windows only.')
        import ctypes
        buffer=ctypes.create_unicode_buffer(32768)
        if not ctypes.windll.kernel32.GetSystemDirectoryW(buffer,len(buffer)):raise VoiceError('Windows system directory unavailable.')
        executable=Path(buffer.value)/({'calculator':'calc.exe','notepad':'notepad.exe'}[reply.target])
        if not executable.is_file():raise VoiceError('The allowlisted Windows application is unavailable.')
        subprocess.Popen([str(executable)],shell=False)
        return 'Windows accepted the launch request for '+reply.target+'. Application visibility is not independently verified.'
    if reply.intent=='web_search' and isinstance(reply.target,str) and 1<=len(reply.target)<=200:
        if any(ord(c)<32 for c in reply.target):raise VoiceError('Invalid search query.')
        url='https://www.google.com/search?'+urlencode({'q':reply.target})
        if not webbrowser.open(url,new=2):raise VoiceError('Default browser could not accept the search request.')
        return 'The default browser accepted the confirmed Google search request. Search results are external, not an offline answer.'
    raise VoiceError('Action is not allowlisted; no command executed.')
