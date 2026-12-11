# Executed verification

11 December2026. Windows, Python3.11.9, PocketSphinx5.1.1, SpeechRecognition3.18.0, pyttsx3 2.99. Separate local environment, exact dependencies in `requirements-lock.txt`.

## Regression checks

- Full suite **20 passed in16.12seconds**. Two upstream deprecation warnings (`aifc`, `audioop`) from SpeechRecognition on Python3.11 were retained, not hidden. Python3.13 compatibility is not claimed.
- Actual native PocketSphinx decoder/model initialized locally without a cloud recognition API. This is not a real-utterance accuracy result.
- Time/date supplied-clock behavior, supported FAQ, affirmative/negated/compound command distinctions, fixed app allowlist, explicit confirmation and encoded fixed-host search.
- Silence, invalid/truncated/long WAV rejected; valid PCM accepted.
- Controlled ASR adapter fixture verifies offline API/error routing. Its injected transcript is **not** represented as actual recognized human speech.
- Controlled TTS worker fixture verifies stdin text (absent from arguments), owned-output validation/read/cleanup, native failure and20second timeout. Its synthetic PCM is **not** claimed as a real installed voice.
- CSV formula protection, JSON text-only history and actual Streamlit AppTest command/confirmation/source behavior.
- After tightening invalid-submission pending-authority clearing, focused UI test **1 passed in7.02seconds**. No external action launched.
- `pip check`: passed. Source compilation passed before final UI authority update; the focused UI and browser checks passed afterward. No clean-machine install claim.

## Actual browser results

**Eight groups passed** on the real loopback app: typed FAQ/source, separate unexecuted confirmation, negated-request clearing, actual server-time answer, microphone-processing prerequisites, both export download-event/HTTP contents, mobile horizontal reflow and no JavaScript page errors. Physical audio/application launches were not activated by these tests.

Three actual screenshots were captured/visually inspected, desktop1440px wide and narrow390×844:

- [Typed offline answer](screenshots/assistant-desktop.png)
- [Prepared but unexecuted action](screenshots/confirmation-desktop.png)
- [Narrow-screen interface](screenshots/assistant-mobile.png)

Screenshots use typed demonstration text and never imply voice recognition or audible success. Download tests assert actual HTTP CSV/JSON bytes; native Save As remains manual.

## Remaining limitations

- Real microphone transcription accuracy, audible playback and actual Windows/browser launch visibility require a consenting local operator. They are **unverified**, not inferred from adapters/decoder initialization.
- Private TTS storage needs strict local ACL verification. The unexpected automation permission principal was not added to the allowed policy.
- English model and installed voices only; accents/noise/voice availability can fail. The app reports unavailability without cloud fallback/fabrication.
- Small explicit FAQ/intent assistant, not an LLM or general knowledge service. Speech is not authentication.
- At most100session history entries; no persistent database, background listener or LAN deployment.
- Hosted CI/publication are recorded only after actual observed results and remote commit/blob verification.
