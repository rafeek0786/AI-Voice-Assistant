# Memory-aware verification

No models are reinstalled by `scripts/setup_assistant.py --verify-only --play-audio`.
The existing private-storage guard runs before verification. The conversation and voice checks run in sequential, short-lived processes; the speech worker is stopped before recognition. A failed phase prevents later phases from starting. Native resources are released even on an error. Timeouts stop verification without reporting success.

Runtime memory reclamation is nonblocking and limited to the application's own idle Qwen instance or speech child. Busy locks prevent interruption. Cold Qwen still requires 1.2 GiB available, loaded Qwen stops below 300 MiB, and speech still requires 750 MiB. Available memory is measured again after reclamation. No unrelated process is closed, no volume is changed, and no model or private-storage check is bypassed.

## Recorded checks (12 December 2026)

- Backend: 195 passed, three dependency deprecation warnings, isolated writable fixture directory.
- Frontend: 18 passed; TypeScript and production build passed.
- Real pinned public-fixture Qwen: 3.416 seconds, parent RSS 517.13 MiB. Explicit model release reduced parent RSS to 43.02 MiB. Available memory rose from 1317.71 to 1780.16 MiB during this run; other processes can affect system memory.
- Real same-checkpoint Kokoro British George: 4.382 seconds cold generation, 2.250 seconds of audio. This is a separate measured run, not a universal speed guarantee.
- Real offline recognition of the generated clip: 1.471 seconds, transcript `hello i am ready to help`. No physical microphone or audible playback was exercised by this fixture check.
- Private installed-asset verification: the operator confirmed actual Qwen, offline recognition and audible British-voice playback passed; reported generation 6.351 seconds. Physical microphone and live Windows controls remain unverified. Speaker audibility is operator-confirmed, not an automated claim.

Model weights, audio recordings and private data are not committed. The existing tiny model can produce factual errors; generated text is not evidence of a completed system action.


## Unresolved operator finding

The operator confirmed JARVIS opens and the British-voice sample is audible, but **the microphone wake phrase does not trigger a response**. This remains unresolved and is intentionally deferred at the operator's request. Actual generated-clip keyword tests do not establish real-microphone wake functionality. No further microphone changes were made after this finding; conversational microphone input, verbal action confirmation and real Windows effects must not be reported as physically verified.
