import io
import struct
import wave
from types import SimpleNamespace

import pytest

from assistant import listening
from assistant.commands import VoiceError


def wav(rate=16000, channels=1):
    stream = io.BytesIO()
    with wave.open(stream, 'wb') as audio:
        audio.setnchannels(channels)
        audio.setsampwidth(2)
        audio.setframerate(rate)
        audio.writeframes(struct.pack('<h', 500) * (rate * channels // 2))
    return stream.getvalue()


class Decoder:
    def __init__(self, results):
        self.results = results
        self.searches = []
        self.pcm = []

    def activate_search(self, search):
        self.searches.append(search)

    def start_utt(self): pass
    def end_utt(self): pass

    def process_raw(self, pcm, no_search, full_utt):
        assert listening.ASR_LOCK.locked()
        assert no_search is False and full_utt is True
        self.pcm.append(pcm)

    def hyp(self):
        value = next(self.results,None)
        return SimpleNamespace(hypstr=value) if value is not None else None


def decoder(monkeypatch, *results):
    instance = Decoder(iter(results))
    monkeypatch.setattr(listening, '_DECODER', instance)
    return instance


def test_command_preserves_actual_freeform_and_converts_stereo_48k(monkeypatch):
    instance = decoder(monkeypatch, 'open calculator')
    result = listening.transcribe(wav(48000, 2), 'command')
    assert result['text'] == 'open calculator'
    assert instance.searches == [None]
    assert len(instance.pcm[0]) == 16000  # half-second, mono 16-bit 16kHz


@pytest.mark.parametrize('general,expected', [
    ('hey jarvis open calculator', 'hey jarvis open calculator'),
    ('a giant is open calculator', 'hey jarvis'),
    ('', 'hey jarvis'),
])
def test_wake_requires_kws_and_never_fabricates_command(monkeypatch, general, expected):
    instance = decoder(monkeypatch, 'hey jarvis', general)
    result = listening.transcribe(wav(), 'wake')
    assert result == dict(text=expected, mode='wake', matched=True, label='wake')
    assert instance.searches == ['jarvis-wake', None]


def test_wake_without_actual_kws_is_ignored(monkeypatch):
    instance = decoder(monkeypatch, None)
    assert listening.transcribe(wav(), 'wake')['text'] == ''
    assert instance.searches == ['jarvis-wake']


@pytest.mark.parametrize('mode,text,matched', [
    ('interrupt', 'stop', True), ('interrupt', 'stop talking', True),
    ('interrupt', 'please stop the timer', False), ('interrupt', 'hello', False),
    ('confirmation', 'confirm', True), ('confirmation', 'cancel', True),
    ('confirmation', 'please confirm', False), ('confirmation', 'confirm shutdown', False),
    ('confirmation', None, False),
])
def test_control_and_confirmation_use_only_exact_open_lm(monkeypatch, mode, text, matched):
    instance = decoder(monkeypatch, text)
    result = listening.transcribe(wav(), mode)
    assert result['matched'] is matched
    assert result['text'] == (text if matched else '')
    assert instance.searches == ([None,'jarvis-stop'] if mode=='interrupt' and not matched else [None])  # confirmations never use a forced grammar


def test_cached_decoder_registers_in_memory_search_once(monkeypatch):
    import pocketsphinx
    constructions = []
    instance = Decoder(iter(['hello', 'hello']))
    registrations = []
    instance.add_keyphrase = lambda *args: registrations.append(args)
    monkeypatch.setattr(pocketsphinx, 'Decoder', lambda **kwargs: constructions.append(kwargs) or instance)
    monkeypatch.setattr(listening, '_DECODER', None)
    listening.transcribe(wav())
    listening.transcribe(wav())
    assert len(constructions) == 1
    assert registrations == [('jarvis-wake', 'hey jarvis'),('jarvis-stop','stop jarvis')]


def test_invalid_audio_never_reaches_decoder(monkeypatch):
    monkeypatch.setattr(listening, '_decoder', lambda: pytest.fail('Invalid audio reached decoder'))
    with pytest.raises(VoiceError): listening.transcribe(b'not wav')


def test_empty_command_is_not_invented(monkeypatch):
    decoder(monkeypatch, None)
    with pytest.raises(VoiceError, match='No intelligible'): listening.transcribe(wav())


def test_stop_keyword_can_interrupt_but_cannot_confirm(monkeypatch):
    instance=decoder(monkeypatch,'stop office','stop jarvis')
    assert listening.transcribe(wav(),'interrupt')['text']=='stop jarvis'
    assert instance.searches==[None,'jarvis-stop']
    instance=decoder(monkeypatch,'can firm','confirm')
    assert listening.transcribe(wav(),'confirmation')['matched'] is False
    assert instance.searches==[None]
