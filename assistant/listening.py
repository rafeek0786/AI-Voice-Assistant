"""RAM-only, mode-aware PocketSphinx recognition using one cached CPU decoder."""
from __future__ import annotations

import os
import re
import threading
from io import BytesIO
from pathlib import Path

from .audio import validate_wav
from .commands import VoiceError

MODES = frozenset(('wake', 'command', 'interrupt', 'confirmation'))
STOP_PHRASES = frozenset(('stop jarvis', 'jarvis stop', 'hey stop jarvis', 'hey jarvis stop', 'stop speaking', 'stop', 'stop talking', 'be quiet', 'quiet', 'cancel speech'))
ASR_LOCK = threading.Lock()
_DECODER = None
_WAKE_SEARCH = 'jarvis-wake'
_STOP_SEARCH = 'jarvis-stop'


def _words(text):
    return re.sub(r'\s+', ' ', text.strip()).rstrip('?.!').lower()


def _decoder():
    """Called only under ASR_LOCK; search changes share the same acoustic model."""
    global _DECODER
    if _DECODER is None:
        import speech_recognition as sr
        from pocketsphinx import Decoder
        model = Path(sr.__file__).resolve().parent / 'pocketsphinx-data' / 'en-US'
        decoder = Decoder(hmm=str(model / 'acoustic-model'),
                          lm=str(model / 'language-model.lm.bin'),
                          dict=str(model / 'pronounciation-dictionary.dict'),
                          samprate=16000, kws_threshold=1e-20, logfn=os.devnull)
        # add_keyphrase creates an in-memory KWS search, never a grammar/file.
        decoder.add_keyphrase(_WAKE_SEARCH, 'hey jarvis')
        decoder.add_keyphrase(_STOP_SEARCH, 'stop jarvis')
        _DECODER = decoder
    return _DECODER


def _decode(decoder, pcm, search=None):
    decoder.activate_search(search)
    decoder.start_utt()
    try:
        decoder.process_raw(pcm, False, True)
    finally:
        decoder.end_utt()
    hypothesis = decoder.hyp()
    return hypothesis.hypstr.strip() if hypothesis is not None else ''


def transcribe(payload, mode='command'):
    """A transcript is evidence only; separate action endpoints grant authority."""
    if mode not in MODES:
        raise VoiceError('Unsupported recognition mode.')
    validate_wav(payload)
    try:
        import speech_recognition as sr
        with sr.AudioFile(BytesIO(payload)) as source:
            data = sr.Recognizer().record(source)
        pcm = data.get_raw_data(convert_rate=16000, convert_width=2)
        with ASR_LOCK:
            decoder = _decoder()
            if mode == 'wake':
                detected = bool(re.search(r'\bhey jarvis\b', _words(_decode(decoder, pcm, _WAKE_SEARCH))))
                if not detected:
                    return _result('', mode, False, None)
                general = _decode(decoder, pcm)
                # KWS can establish the wake phrase, but cannot invent a command
                # when the independent free-form search misses that phrase.
                text = general if re.search(r'\bhey jarvis\b', _words(general)) else 'hey jarvis'
                return _result(text, mode, True, 'wake')
            text = _decode(decoder, pcm)
            if mode == 'interrupt' and _words(text) not in STOP_PHRASES:
                detected = _words(_decode(decoder, pcm, _STOP_SEARCH))
                if re.search(r'\bstop jarvis\b', detected):
                    return _result('stop jarvis',mode,True,'interrupt')
    except VoiceError:
        raise
    except (ImportError, OSError, RuntimeError, ValueError) as error:
        raise VoiceError('Offline PocketSphinx/model is unavailable. No cloud fallback or fabricated transcript.') from error
    if len(text) > 300:
        raise VoiceError('Transcript exceeds the supported command length. Record a shorter request.')
    words = _words(text)
    if mode == 'interrupt':
        matched = words in STOP_PHRASES
        return _result(text if matched else '', mode, matched, 'interrupt' if matched else None)
    if mode == 'confirmation':
        matched = words in ('confirm', 'cancel')
        return _result(text if matched else '', mode, matched, words if matched else None)
    if not text:
        raise VoiceError('No intelligible transcript. No action executed.')
    return _result(text, mode, True, 'command')


def _result(text, mode, matched, label):
    if len(text) > 300:
        raise VoiceError('Transcript exceeds the supported command length. Record a shorter request.')
    return dict(text=text, mode=mode, matched=matched, label=label)
