# Architecture

```mermaid
flowchart LR
  Mic[Consented browser recording / PCM WAV] --> Validate[Bounded audio validation]
  Validate --> ASR[Offline PocketSphinx]
  ASR --> Review[Human transcript review]
  Typed[Clearly labelled typed input] --> Review
  Review --> Intent[Explicit rules + small offline FAQ]
  Intent --> Answer[Time/date/FAQ or unsupported]
  Intent --> Prepared[Allowlisted prepared action]
  Prepared --> Confirm[Separate explicit confirmation]
  Confirm --> Action[Fixed Windows app / encoded HTTPS search]
  Answer --> TTS[Private bounded local TTS worker]
  TTS --> Playback[Actual WAV player]
  Intent --> History[Bounded in-memory source-labelled history]
```

No arbitrary shell, external speech API, LLM, account operation or background listener. `commands.py` owns intent/confirmation/allowlists; `audio.py` validates and adapts actual recognition/TTS; `tts_worker.py` receives text via stdin and only writes a recognized owned private path. `storage.py` verifies private permissions; `reporting.py` exports text-only history. App state clears old prepared authority on new attempts.
