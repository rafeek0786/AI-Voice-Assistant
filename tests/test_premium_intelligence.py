import builtins
import pytest
from assistant import intelligence, actions
from assistant.commands import VoiceError

@pytest.mark.parametrize('text',['do not open calculator','open calculator and open notepad','open calculator; shutdown computer','never shutdown computer','type hello then shutdown computer','search for cats & dogs'])
def test_negation_and_compound_never_prepare(text):
    assert actions.prepare(text) is None

@pytest.mark.parametrize('expression,expected',[('2+3*4',14),('(2+3)*4',20),('2**8',256),('-8/2',-4),('17%5',2)])
def test_calculator(expression,expected):assert intelligence.calculate(expression)==expected

@pytest.mark.parametrize('expression',['__import__("os")','2**999999','1/0','9**9**9','1e999','sum([1])'])
def test_calculator_refuses_unsafe_input(expression):
    with pytest.raises(VoiceError):intelligence.calculate(expression)

def test_identity_and_faq_remain_grounded():
    assert intelligence.answer('who are you')['intent']=='identity'
    assert intelligence.answer('what is machine learning')['intent']=='offline_faq'
    assert intelligence.answer('calculate 3*(8+2)')['text'].endswith('30')

def test_missing_telemetry_does_not_invent_values(monkeypatch):
    native=builtins.__import__
    def importing(name,*args,**kwargs):
        if name=='psutil':raise ImportError()
        return native(name,*args,**kwargs)
    monkeypatch.setattr(builtins,'__import__',importing)
    result=intelligence.telemetry()
    assert result['available'] is False and result['cpu_percent'] is None and result['battery_percent'] is None

def test_llm_disabled_and_ram_gate(monkeypatch):
    monkeypatch.delenv('JARVIS_OLLAMA_MODEL',raising=False)
    assert intelligence.ollama_answer('question',[],{'available':True,'memory_available_gb':8})[0] is None
    monkeypatch.setenv('JARVIS_OLLAMA_MODEL','existing-model')
    assert '4 GB' in intelligence.ollama_answer('question',[],{'available':True,'memory_available_gb':1})[1]

def test_llm_connection_failure_is_honest(monkeypatch):
    monkeypatch.setenv('JARVIS_OLLAMA_MODEL','existing-model')
    def refused(self):raise ConnectionRefusedError()
    monkeypatch.setattr(intelligence.http.client.HTTPConnection,'connect',refused)
    text,reason=intelligence.ollama_answer('question',[],{'available':True,'memory_available_gb':8})
    assert text is None and 'unavailable' in reason

def test_fixed_website_search_and_natural_power_only_prepare():
    assert actions.prepare('open youtube and search for python tutorials').kind=='website'
    assert actions.prepare('search google for Python documentation').kind=='web_search'
    assert actions.prepare('restart my laptop').target=='restart'
    assert actions.prepare('lock my laptop').target=='lock'
    assert actions.prepare('shut down my laptop').target=='shutdown'
    assert actions.prepare('do not open youtube and search for cats') is None
    assert actions.prepare('open youtube and search for cats and shutdown computer') is None

def test_typing_requires_foreground_allowlist(monkeypatch):
    monkeypatch.setattr(actions,'foreground',lambda:(123,'powershell.exe'))
    with pytest.raises(VoiceError):actions.prepare('type hello')

def test_foreground_change_blocks_confirmed_input(monkeypatch):
    from assistant.api import Session
    monkeypatch.setattr(actions,'foreground',lambda:(456,'notepad.exe'))
    if actions.os.name=='nt':
        with pytest.raises(VoiceError,match='Foreground app changed'):
            actions.execute(actions.Action('type','hello','Type hello',123),Session())

def test_close_without_owned_process_never_sends_window_message():
    from assistant.api import Session
    if actions.os.name=='nt':
        with pytest.raises(VoiceError,match='No live process'):
            actions.execute(actions.Action('close','notepad','Close notepad'),Session())


def test_actual_recognizer_notepad_plural_is_only_an_allowlisted_plan(monkeypatch):
    monkeypatch.setattr(actions,'installed_apps',lambda:{'notepad':'verified-installed-path'})
    assert actions.prepare('open note pads').target=='notepad'
    assert actions.prepare('do not open note pads') is None
    assert actions.prepare('open note pads and restart computer') is None
