# Premium local architecture

```mermaid
flowchart LR
 UI[React cinematic workspace] --> Boundary[Loopback peer Host Origin cookie CSRF]
 Mic[Consented PCM capture] --> STT[Offline PocketSphinx]
 STT --> Intent[Deterministic intent and wake routing]
 Boundary --> Intent
 Intent --> Answer[Time telemetry math authored notes]
 Intent --> Plan[Allowlisted action preview]
 Plan --> Confirm[Expiring session-bound single-use confirmation]
 Confirm --> Native[Restricted Windows API]
 Answer --> Voice[Verified British Kokoro CPU worker]
 Voice --> Audio[Actual WAV playback and analyser]
 LLM[Optional bounded localhost Ollama] --> Answer
```

LLM output never enters the action executor. Conversations, confirmations, timers, previews and common audio cache are bounded RAM; strict private storage holds only verified local voice assets and owned legacy speech temporaries. Native original command/audio/storage modules and legacy Streamlit remain unchanged. See [API](API.md), [voice/AI details](VOICE_AND_AI.md) and [verification](VERIFICATION.md).

## Preserved legacy architecture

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
