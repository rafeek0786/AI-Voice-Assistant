from datetime import datetime,timezone
import pytest
from assistant.commands import respond,execute,VoiceError,Reply

def test_actual_time_date_and_offline_faq():
    clock=datetime(2026,12,11,10,30,tzinfo=timezone.utc)
    assert '10:30 AM UTC' in respond('What time is it?',clock).text
    assert '11 December 2026' in respond('what is the date',clock).text
    assert respond('What is machine learning?').intent=='offline_faq'
    assert respond('who are you').intent=='offline_faq'
    assert respond('unsupported question').intent=='unsupported'

@pytest.mark.parametrize('command',['do not open calculator','open calculator & del files','open notepad C:/private.txt','launch cmd','run powershell','delete my files','without opening calculator','open calculator; shutdown'])
def test_negated_compound_or_nonallowlisted_actions_do_not_execute(command):
    result=respond(command);assert result.intent=='unsupported' and not result.confirmation_required

def test_affirmative_launch_is_prepared_but_requires_confirmation():
    reply=respond('Please open the calculator please')
    assert reply.intent=='launch' and reply.target=='calculator' and reply.confirmation_required
    with pytest.raises(VoiceError):execute(reply)
    with pytest.raises(VoiceError):execute(Reply('bad','launch','powershell',True),True)

def test_search_fixed_host_and_encoded_query(monkeypatch):
    urls=[];monkeypatch.setattr('webbrowser.open',lambda url,new:urls.append(url) or True)
    reply=respond('search for Python & security')
    assert urls==[]
    execute(reply,True)
    assert urls==['https://www.google.com/search?q=python+%26+security']
    with pytest.raises(VoiceError):execute(reply,False)

def test_empty_long_and_control_character_commands_rejected():
    for text in ('','x'*301,'open\ncalculator'):
        with pytest.raises(VoiceError):respond(text)
