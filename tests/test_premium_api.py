import time
import pytest
from fastapi.testclient import TestClient
from assistant.api import create_app
from assistant import actions

def stub_transcript(monkeypatch,text):
    import assistant.listening
    monkeypatch.setattr(assistant.listening,'transcribe',lambda raw,mode:dict(text=text,mode=mode,matched=bool(text),label=None))

@pytest.fixture
def client():
    with TestClient(create_app(),base_url='http://127.0.0.1:8605',client=('127.0.0.1',42000)) as c:yield c

def bootstrap(client):
    response=client.get('/api/state');assert response.status_code==200
    return {'X-CSRF-Token':response.json()['csrf_token']}

def test_cookie_auth_csrf_and_export(client):
    assert client.post('/api/message',json={'text':'hello'}).status_code==401
    headers=bootstrap(client)
    cookie=client.cookies.get('jarvis_session');assert cookie
    assert client.post('/api/message',json={'text':'hello'}).status_code==403
    r=client.post('/api/message',json={'text':'what is ram','source':'typed'},headers=headers)
    assert r.status_code==200 and r.json()['reply']['intent']=='offline_faq'
    assert len(client.get('/api/history.json').json()['messages'])==2
    assert client.get('/api/history.csv').text.startswith('id,role,text')

@pytest.mark.parametrize('headers',[{'Host':'evil.example'},{'Origin':'https://evil.example'},{'X-Forwarded-For':'127.0.0.1'},{'Forwarded':'for=127.0.0.1'},{'Sec-Fetch-Site':'cross-site'}])
def test_local_boundary_rejects_cross_origin_and_proxy(client,headers):assert client.get('/api/state',headers=headers).status_code==403

def test_nonloopback_client_rejected():
    with TestClient(create_app(),base_url='http://127.0.0.1:8605',client=('192.168.1.10',3)) as c:assert c.get('/api/state').status_code==403

def test_confirmations_are_session_bound_single_use_and_never_automatic(client,monkeypatch):
    executed=[]
    monkeypatch.setattr(actions,'execute',lambda action,session:executed.append(action) or 'Confirmed test action')
    headers=bootstrap(client)
    response=client.post('/api/message',json={'text':'timer for 10 seconds'},headers=headers)
    identifier=response.json()['pending_actions'][0]['id'];assert executed==[]
    other=TestClient(client.app,base_url='http://127.0.0.1:8605',client=('127.0.0.1',42001))
    try:
        other_headers=bootstrap(other)
        assert other.post('/api/action/confirm',json={'id':identifier},headers=other_headers).status_code==409
    finally:other.close()
    assert client.post('/api/action/confirm',json={'id':identifier},headers=headers).status_code==200
    assert len(executed)==1
    assert client.post('/api/action/confirm',json={'id':identifier},headers=headers).status_code==409

def test_cancel_expiry_and_delete(client):
    headers=bootstrap(client)
    result=client.post('/api/message',json={'text':'timer 1 seconds'},headers=headers).json()
    identifier=result['pending_actions'][0]['id']
    assert client.post('/api/action/cancel',json={'id':identifier},headers=headers).status_code==200
    assert client.post('/api/action/confirm',json={'id':identifier},headers=headers).status_code==409
    result=client.post('/api/message',json={'text':'timer 1 seconds'},headers=headers).json();identifier=result['pending_actions'][0]['id']
    session=next(iter(client.app.state.sessions.sessions.values()));session.pending[identifier]['deadline']=time.monotonic()-1
    assert client.post('/api/action/confirm',json={'id':identifier},headers=headers).status_code==409
    assert client.delete('/api/session',headers=headers).status_code==200
    assert client.get('/api/history.json').status_code==401

def test_validation_and_audio_bound_before_recognition(client):
    headers=bootstrap(client)
    assert client.post('/api/message',json={'text':'hello','source':'cloud'},headers=headers).status_code==422
    assert client.post('/api/message',json={'text':'hello','execute':True},headers=headers).status_code==422
    r=client.post('/api/transcribe',content=b'not wave',headers={**headers,'Content-Type':'audio/wav'})
    assert r.status_code==422
    r=client.post('/api/transcribe',content=b'x',headers={**headers,'Content-Length':str(6*1024*1024),'Content-Type':'audio/wav'})
    assert r.status_code==413

def test_negation_has_no_pending_action(client,monkeypatch):
    monkeypatch.delenv('JARVIS_OLLAMA_MODEL',raising=False)
    headers=bootstrap(client)
    result=client.post('/api/message',json={'text':'do not open calculator'},headers=headers).json()
    assert result['pending_actions']==[]

def test_no_action_exec_on_transcribe(client,monkeypatch):
    import assistant.listening
    stub_transcript(monkeypatch,'shutdown computer')
    headers=bootstrap(client)
    result=client.post('/api/transcribe',content=b'test',headers={**headers,'Content-Type':'audio/wav'})
    assert result.json()['text']=='shutdown computer'
    assert client.get('/api/state').json()['pending_actions']==[]


def test_new_message_and_recording_invalidate_old_confirmation(client,monkeypatch):
    import assistant.listening
    headers=bootstrap(client)
    identifier=client.post('/api/message',json={'text':'timer 2 seconds'},headers=headers).json()['pending_actions'][0]['id']
    client.post('/api/message',json={'text':'hello'},headers=headers)
    assert client.post('/api/action/confirm',json={'id':identifier},headers=headers).status_code==409
    identifier=client.post('/api/message',json={'text':'timer 2 seconds'},headers=headers).json()['pending_actions'][0]['id']
    stub_transcript(monkeypatch,'hello')
    client.post('/api/transcribe',content=b'test',headers={**headers,'Content-Type':'audio/wav'})
    assert client.post('/api/action/confirm',json={'id':identifier},headers=headers).status_code==409

def test_failure_still_consumes_confirmation(client,monkeypatch):
    from assistant.commands import VoiceError
    headers=bootstrap(client)
    identifier=client.post('/api/message',json={'text':'timer 2 seconds'},headers=headers).json()['pending_actions'][0]['id']
    def fail(*args):raise VoiceError('Test execution failure')
    monkeypatch.setattr(actions,'execute',fail)
    assert client.post('/api/action/confirm',json={'id':identifier},headers=headers).status_code==422
    assert client.post('/api/action/confirm',json={'id':identifier},headers=headers).status_code==409

@pytest.mark.parametrize('word',['confirm','cancel',' Confirm. '])
def test_exact_spoken_confirmation_preserves_id_without_executing(client,monkeypatch,word):
    import assistant.listening
    executed=[]
    monkeypatch.setattr(actions,'execute',lambda action,session:executed.append(action) or 'Confirmed test action')
    headers=bootstrap(client)
    identifier=client.post('/api/message',json={'text':'timer 2 seconds'},headers=headers).json()['pending_actions'][0]['id']
    stub_transcript(monkeypatch,word)
    result=client.post('/api/transcribe',content=b'test',headers={**headers,'Content-Type':'audio/wav'})
    assert result.status_code==200 and executed==[]
    assert client.get('/api/state').json()['pending_actions'][0]['id']==identifier
    endpoint='cancel' if word=='cancel' else 'confirm'
    assert client.post('/api/action/'+endpoint,json={'id':identifier},headers=headers).status_code==200
    assert len(executed)==(0 if endpoint=='cancel' else 1)
    assert client.post('/api/action/confirm',json={'id':identifier},headers=headers).status_code==409

def test_failed_recognition_clears_pending_authority(client,monkeypatch):
    import assistant.listening
    from assistant.commands import VoiceError
    headers=bootstrap(client)
    identifier=client.post('/api/message',json={'text':'timer 2 seconds'},headers=headers).json()['pending_actions'][0]['id']
    def failed(raw,mode):raise VoiceError('No intelligible speech')
    monkeypatch.setattr(assistant.listening,'transcribe',failed)
    assert client.post('/api/transcribe',content=b'test',headers={**headers,'Content-Type':'audio/wav'}).status_code==422
    assert client.post('/api/action/confirm',json={'id':identifier},headers=headers).status_code==409

def test_new_typed_request_supersedes_in_progress_recognition(client,monkeypatch):
    import assistant.listening
    headers=bootstrap(client)
    identifier=client.post('/api/message',json={'text':'timer 2 seconds'},headers=headers).json()['pending_actions'][0]['id']
    def recognition_with_newer_request(raw,mode):
        # Native recognition runs off-loop, allowing a new typed HTTP request.
        newer=client.post('/api/message',json={'text':'hello'},headers=headers)
        assert newer.status_code==200 # independent recognition permits the new typed request
        return dict(text='confirm',mode=mode,matched=True,label='confirm')
    monkeypatch.setattr(assistant.listening,'transcribe',recognition_with_newer_request)
    assert client.post('/api/transcribe',content=b'test',headers={**headers,'Content-Type':'audio/wav'}).status_code==409
    assert client.post('/api/action/confirm',json={'id':identifier},headers=headers).status_code==409

@pytest.mark.parametrize('text',['please confirm','confirm shutdown','confirm and restart'])
def test_nonexact_confirmation_words_invalidate_authority(client,monkeypatch,text):
    import assistant.listening
    headers=bootstrap(client)
    identifier=client.post('/api/message',json={'text':'timer 2 seconds'},headers=headers).json()['pending_actions'][0]['id']
    stub_transcript(monkeypatch,text)
    assert client.post('/api/transcribe',content=b'test',headers={**headers,'Content-Type':'audio/wav'}).status_code==200
    assert client.post('/api/action/confirm',json={'id':identifier},headers=headers).status_code==409


@pytest.mark.parametrize('mode',['wake','interrupt'])
@pytest.mark.parametrize('failed',[False,True])
def test_background_recognition_preserves_pending_and_generation_while_worker_busy(client,monkeypatch,mode,failed):
    from assistant import api,listening
    from assistant.commands import VoiceError
    headers=bootstrap(client)
    identifier=client.post('/api/message',json={'text':'timer 2 seconds'},headers=headers).json()['pending_actions'][0]['id']
    session=next(iter(client.app.state.sessions.sessions.values()))
    generation=session.generation
    def recognize(raw,recognition_mode):
        assert recognition_mode==mode
        if failed:raise VoiceError('No intelligible speech')
        return dict(text='',mode=mode,matched=False,label=None)
    monkeypatch.setattr(listening,'transcribe',recognize)
    assert api.WORKER.acquire(False)
    try:
        response=client.post('/api/transcribe',content=b'test',headers={**headers,'Content-Type':'audio/wav','X-Recognition-Mode':mode})
    finally:api.WORKER.release()
    assert response.status_code==(422 if failed else 200)
    assert session.generation==generation
    assert identifier in session.pending


def test_background_recognition_does_not_discard_inflight_reply(client,monkeypatch):
    from assistant import intelligence
    headers=bootstrap(client)
    stub_transcript(monkeypatch,'')
    def answer(*args):
        response=client.post('/api/transcribe',content=b'test',headers={**headers,'Content-Type':'audio/wav','X-Recognition-Mode':'interrupt'})
        assert response.status_code==200
        return dict(text='Completed reply',intent='test')
    monkeypatch.setattr(intelligence,'answer',answer)
    response=client.post('/api/message',json={'text':'hello'},headers=headers)
    assert response.status_code==200
    assert response.json()['reply']['text']=='Completed reply'


def test_recognition_mode_validation_preserves_state(client):
    headers=bootstrap(client)
    identifier=client.post('/api/message',json={'text':'timer 2 seconds'},headers=headers).json()['pending_actions'][0]['id']
    session=next(iter(client.app.state.sessions.sessions.values()))
    generation=session.generation
    response=client.post('/api/transcribe',content=b'test',headers={**headers,'Content-Type':'audio/wav','X-Recognition-Mode':'approve'})
    assert response.status_code==422
    assert session.generation==generation and identifier in session.pending
