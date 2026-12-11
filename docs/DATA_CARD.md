# Speech/data card

No personal recordings are included. Public screenshots use typed demonstration questions, never fake voice transcripts. Offline English acoustic/language recognition comes from installed PocketSphinx/SpeechRecognition packages and their retained notices. Local TTS uses installed system voices, not a paid voice API or cloned identity.

Tests initialize the actual native decoder. Controlled ASR/TTS adapter fixtures validate routing, errors and cleanup; synthetic PCM is not represented as a real person saying the injected transcript. Real microphone/transcription accuracy and audible playback are separate operator tests, not inferred from unit tests.

Input bounds:16-bit PCM WAV,8–48kHz mono/stereo,0.2–15seconds, ≤5MB. Silent/truncated data is rejected. The recognizer can mishear; review is mandatory before action preparation. Voice is not authorization/authentication. Command history is session-memory text, capped100; raw audio is absent from exports. Owned TTS temporary files use strict private storage and are removed. No passwords or secrets should be entered/recorded.
