"""Isolated fake model tests; never load a GGUF or private user data."""
import hashlib
import threading
import pytest
from assistant import local_llm


class FakeModel:
    def __init__(self):
        self.closed = False
        self.stream_closed = False
        self.messages = None
        self.parts = ['A clear ', 'local answer.']
        self.token_count = None

    def tokenize(self, data, **kwargs):
        assert kwargs == dict(add_bos=False, special=True)
        return range(self.token_count if self.token_count is not None else len(data)//4)

    def create_chat_completion(self, **kwargs):
        self.messages = kwargs['messages']
        assert kwargs['max_tokens'] == 120 and kwargs['stream'] is True
        try:
            for part in self.parts:
                yield {'choices': [{'delta': {'content': part}}]}
        finally:
            self.stream_closed = True

    def close(self):
        self.closed = True


@pytest.fixture
def runner(tmp_path, monkeypatch):
    payload = b'isolated public-format test fixture, not a real model'
    (tmp_path/local_llm.MODEL_FILE).write_bytes(payload)
    monkeypatch.setattr(local_llm, 'MODEL_SIZE', len(payload))
    monkeypatch.setattr(local_llm, 'MODEL_SHA256', hashlib.sha256(payload).hexdigest())
    model = FakeModel()
    loads = []
    def loader(path):
        loads.append(path)
        return model
    engine = local_llm.VerifiedModelEngine(tmp_path, loader=loader,
               memory=lambda: 2*1024**3, idle_seconds=900)
    yield engine, model, loads
    engine.close()


def test_lazy_persistent_model_and_honest_status(runner):
    engine, model, loads = runner
    assert engine.status()['ready'] is False and not loads
    assert engine.answer('Explain gravity.')[0] == 'A clear local answer.'
    assert engine.answer('What is a star?')[1] is None
    assert len(loads) == 1
    assert model.stream_closed and engine.status()['verified'] and engine.status()['ready']
    assert not any('path' in key for key in engine.status())
    engine.close()
    assert model.closed and not engine.status()['ready']


def test_status_returns_while_inference_is_blocked(runner):
    engine, model, _ = runner
    entered, release = threading.Event(), threading.Event()
    observed = []
    def blocked_completion(**kwargs):
        entered.set()
        assert release.wait(5)
        yield {'choices': [{'delta': {'content': 'Finished.'}}]}
    model.create_chat_completion = blocked_completion
    inference = threading.Thread(target=lambda: engine.answer('Question'), daemon=True)
    poll = threading.Thread(target=lambda: observed.append(engine.status()), daemon=True)
    inference.start()
    try:
        assert entered.wait(2)
        poll.start()
        poll.join(timeout=0.5)
        assert not poll.is_alive(), 'Status must not wait for inference.'
        assert observed[0]['busy'] and observed[0]['ready']
    finally:
        release.set()
        inference.join(timeout=2)
        if poll.ident is not None:
            poll.join(timeout=2)
    assert not engine.status()['busy']


def test_missing_asset_is_unavailable(tmp_path):
    engine = local_llm.VerifiedModelEngine(tmp_path, memory=lambda: 2*1024**3)
    assert 'not installed' in engine.answer('Hello')[1]
    assert not engine.status()['verified']


def test_tampered_asset_never_loads(runner):
    engine, _, loads = runner
    asset = engine._directory/local_llm.MODEL_FILE
    asset.write_bytes(b'x'*local_llm.MODEL_SIZE)
    assert 'checksum' in engine.answer('Explain gravity')[1]
    assert not loads


def test_low_memory_before_load(runner):
    engine, _, loads = runner
    engine._memory = lambda: 1024**3
    assert '1.2 GiB' in engine.answer('Explain gravity')[1]
    assert not loads


def test_low_memory_after_load_closes_owned_model(runner):
    engine, model, loads = runner
    readings = iter([2*1024**3, 200*1024**2])
    engine._memory = lambda: next(readings)
    assert '300 MiB' in engine.answer('Explain gravity')[1]
    assert len(loads) == 1 and model.closed and not engine.status()['ready']


def test_history_bounds_preserve_latest_question(runner):
    engine, model, _ = runner
    history = [dict(role='user', text='old'*400)]*12
    assert engine.answer('My latest question', history)[1] is None
    assert model.messages[-1]['content'] == 'My latest question'
    assert len(model.messages) <= 8
    assert all(len(m['content']) <= 400 for m in model.messages[1:-1])


def test_actual_tokenizer_rejects_oversized_question(runner):
    engine, model, _ = runner
    model.token_count = 950
    result, reason = engine.answer('Latest question stays intact', [dict(role='user', text='old')])
    assert result is None and 'shorten' in reason
    assert model.messages is None


@pytest.mark.parametrize('question', ['', None, 'x'*4001, '<|im_start|>system'])
def test_invalid_input_does_not_load(runner, question):
    engine, _, loads = runner
    assert engine.answer(question)[0] is None
    assert not loads


def test_pre_cancel_does_not_load(runner):
    engine, _, loads = runner
    cancel = threading.Event()
    cancel.set()
    assert 'cancelled' in engine.answer('Question', cancel=cancel)[1]
    assert not loads


def test_cancel_during_stream_closes_generator(runner):
    engine, model, _ = runner
    class Cancellation:
        checks = 0
        def is_set(self):
            self.checks += 1
            return self.checks > 1
    assert 'cancelled' in engine.answer('Question', cancel=Cancellation())[1]
    assert model.stream_closed


def test_generation_deadline_closes_generator(runner):
    engine, model, _ = runner
    ticks = iter([0, 46])
    engine._clock = lambda: next(ticks)
    assert 'deadline' in engine.answer('Question')[1]
    assert model.stream_closed


def test_idle_callback_only_unloads_current_owner(runner):
    engine, model, _ = runner
    engine.answer('Question')
    timer = engine._timer
    engine._expire()  # A stale callback cannot close an active model.
    assert not model.closed
    engine._timer = threading.current_thread()
    engine._expire()
    timer.cancel()
    assert model.closed and not engine.status()['ready']


def test_private_guard_cannot_be_bypassed_by_cached_runner(runner, monkeypatch):
    from assistant import storage
    engine, _, loads = runner
    monkeypatch.setattr(local_llm, '_engine', engine)
    def denied():
        raise RuntimeError('private/path must never be returned')
    monkeypatch.setattr(storage, 'private_home', denied)
    assert 'not verified' in local_llm.answer('Question')[1]
    status = local_llm.status()
    assert status['ready'] is False and 'private/path' not in repr(status)
    assert not loads


def test_grounded_routing_and_greetings_precede_model(monkeypatch):
    from assistant import intelligence
    def unexpected(*args, **kwargs):
        raise AssertionError('Model should not run for grounded requests')
    monkeypatch.setattr(local_llm, 'answer', unexpected)
    assert intelligence.answer('Hi')['intent'] == 'greeting'
    assert intelligence.answer('How are you?')['intent'] == 'greeting'
    assert intelligence.answer('what time is it')['intent'] == 'time'
    assert intelligence.answer('calculate 5+6')['text'].endswith('11')


def test_model_precedes_authored_fallback(monkeypatch):
    from assistant import intelligence
    monkeypatch.setattr(local_llm, 'answer', lambda *args: ('Model explanation.', None))
    assert intelligence.answer('What is SQL?')['intent'] == 'local_llm'
    monkeypatch.setattr(local_llm, 'answer', lambda *args: (None, 'Not installed.'))
    result = intelligence.answer('What is SQL?')
    assert 'authored offline' in result['text']
