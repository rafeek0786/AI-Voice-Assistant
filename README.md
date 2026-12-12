<p align="center"><img src="docs/banner.svg" alt="JARVIS · local intelligence and explicit control" width="100%" /></p>

# JARVIS · Personal Intelligence

[![Functional checks](https://github.com/rafeek0786/AI-Voice-Assistant/actions/workflows/tests.yml/badge.svg)](https://github.com/rafeek0786/AI-Voice-Assistant/actions/workflows/tests.yml)
![React](https://img.shields.io/badge/React-19-DB2777?logo=react&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.11-6366F1?logo=python&logoColor=white)
[![MIT source](https://img.shields.io/badge/Source-MIT-F472B6)](LICENSE)

**A local Windows assistant with offline British speech, a cinematic audio-reactive interface and explicitly confirmed system control.** Custom React/TypeScript, FastAPI, PocketSphinx, Kokoro ONNX and restricted Windows APIs. CPU only; no paid key, cloud speech or background service required.

> Genuine offline speech generation and recognition are verified. Physical microphone, audible playback, actual Windows action effects and real Ollama inference remain unverified. Optional language-model answers are separate from deterministic actions. See [actual verification](docs/VERIFICATION.md).

![Actual cosmic-magenta workspace](docs/screenshots/premium-idle-desktop.png)

## Quick Start — Windows

> **Machine-specific:** These steps use Mohammed Rafeek’s existing project folder and private Python environment. Other users should follow the general installation instructions below.

1. In VS Code, choose **File → Open Folder…** and open **Desktop → projects → AI-Voice-Assistant**.
2. Choose **Terminal → New Terminal**. Use a **PowerShell** terminal.
3. Copy this single command, paste it into the terminal, and press **Enter**:

   ```powershell
   & "$env:USERPROFILE\Documents\PortfolioRebuild-Private\envs\AI-Voice-Assistant\Scripts\python.exe" scripts/start.py
   ```

4. Open **http://127.0.0.1:8605** in your browser.
5. To stop the application, click the same terminal and press **Ctrl+C**.

## What works

- **Local answers:** actual time/date, measured CPU/RAM/battery/home-volume storage, timestamps, bounded arithmetic and labelled authored educational notes. SQL/Python explanations and limited topic follow-ups work without an LLM.
- **Optional broader conversation:** fixed-loopback Ollama adapter with short context, bounded output, resource gate and honest unavailable fallback. LLM text cannot invoke Windows actions.
- **British neural speech:** George/Lewis, pinned public int8 Kokoro assets, unchanged voice quality, background model preload, warm inference, explicit system fallback, playback volume/mute/stop and speed 0.75–1.30 for neural voices.
- **Hands-free routes:** consented local PCM capture, offline STT, “Hey JARVIS”, timed follow-ups, push-to-talk, sleep and stop-listening. During playback, only an exact stop phrase may interrupt; no speech-triggered system action occurs from playback recognition.
- **Cinematic core:** original concentric rings, particles and radar; waveform/frequency changes use actual microphone or playback analyser samples. Processing/speaking indicators reflect actual state, not random data. Reduced-motion support and bounded redraw rate.
- **Guarded Windows control:** installed-app discovery, fixed-site browser searches, supported foreground input/media/volume controls, session timers and separately confirmed power requests. No arbitrary shell, file deletion or unrestricted app path.
- **Control and privacy:** session-bound expiring single-use confirmations, new-input invalidation, emergency audio stop, clear errors, bounded RAM history, CSV/JSON export, keyboard access and responsive layout.

## Windows setup

Python 3.11 and Node.js 22.12+ with npm. Use a normal terminal in this source folder:

```powershell
py -3.11 scripts/install.py --dev
& "$env:USERPROFILE/Documents/PortfolioRebuild-Private/envs/AI-Voice-Assistant/Scripts/python.exe" scripts/setup_voice.py
& "$env:USERPROFILE/Documents/PortfolioRebuild-Private/envs/AI-Voice-Assistant/Scripts/python.exe" scripts/start.py
```

Open **http://127.0.0.1:8605**. Stop **Ctrl+C**. Setup builds the frontend; the backend serves the complete UI/API on loopback with proxy-header trust disabled. No startup registration, administrator elevation or LAN listener is installed.

The existing strict private-storage bootstrap is preserved. Environments and voice assets remain outside OneDrive and GitHub. Optional override before installation and every run: `$env:PORTFOLIO_PRIVATE_ROOT = Join-Path $env:LOCALAPPDATA 'PortfolioRebuild-Private'`. Do not bypass an ACL error. A restricted tool session may be unable to read Windows ACLs through its child process; run setup/verification in your normal PowerShell instead of weakening the guard.

Models download once: approximately 142MB combined, verified by pinned sizes/SHA-256. Interrupted downloads are preserved. See [safe recovery procedure](docs/VOICE_AND_AI.md). Typed functions work without installed voice assets. Neural speech requires at least 750MiB verified available RAM and a working CPU runtime.

## Try the complete workflow

1. Type **What is machine learning?**, **What is SQL?**, then **Give me an example**. Authored notes are labelled; examples do not execute code or database queries.
2. Ask **How much battery is remaining?**. The answer uses actual host data; unavailable values are explicit.
3. Open Voice & privacy, select George/Lewis, set volume and enable the microphone only after reading consent. Headphones are recommended. Say **Hey JARVIS, what time is it?**. Follow-up questions work within the chosen conversation window.
4. Say **Go to sleep** for wake-only monitoring, **Stop listening** to release the microphone, or **Stop JARVIS** during playback. Recognition latency and noise can affect these routes; visible Stop controls and typed input remain available.
5. Ask **Open Visual Studio Code**. Only a recognized installed path is eligible. Review the pending action and separately say **confirm** or click Confirm. Acceptance by Windows is reported honestly, not as independently verified window visibility.
6. Ask **Open YouTube and search for Python tutorials**. Confirm only if you want the query sent externally. Search results are external; the app does not invent retrieved facts.
7. **Type good morning** prepares literal Unicode typing only into foreground Notepad/VS Code. Confirm separately; no Enter is sent. A focus change blocks input. Do not use it for passwords/secrets.
8. **Set a timer for 5 minutes** creates a session-only timer after confirmation. Keep this application active; no system reminder after shutdown is promised.
9. **Restart my laptop** prepares a protected action. Cancel during demonstrations. Real restart/shutdown/lock were not executed in tests; confirmation is mandatory and unsaved apps are not force-closed.
10. Export session history only after reviewing its contents. It may contain private command text; no raw audio is exported.

## Practical limits

This is a local personal assistant, not speech authentication or a remotely accessible Windows controller. All system actions require a separate action-specific confirmation. Only owned launched windows can receive a non-forced close request; apps handing off to existing processes may not be closable. Browser input and literal typing depend on foreground ownership and Windows permissions. Arbitrary files/folders, brightness control and screenshots are not exposed as fake controls.

The wake phrase uses bounded local utterance recognition, not a specialized low-power keyword model. English PocketSphinx can misrecognize speech; headphones and transcript review are important. Capture clips are at most ten seconds in the UI; uploaded WAV supports 0.2–15 seconds. No audio recording is stored by the premium interface. History retains at most 100 messages; session expiry is 30 idle minutes, maximum four sessions. Long answers keep full text and label the first-600-character audio preview.

Measured British voice: initial fixed-phrase cold call 15.03s; warm-worker run cold 12.541s / warm 9.376s, 418.57MiB sampled peak. These are separate observed runs, not a universal latency/quality guarantee. It is not real-time streaming. The warm child releases memory after 90 idle seconds; only public common replies use a bounded RAM audio cache. [Measurement details and licenses](docs/VOICE_AND_AI.md).

## Local conversation and memory-aware verification

JARVIS uses the pinned Qwen2.5-0.5B-Instruct Q4_K_M model locally on CPU for general questions and follow-ups. Grounded time, arithmetic and device answers remain separate. Generated answers can be incorrect; the model cannot authorize Windows actions. Kokoro retains the British male `bm_george` voice. No paid service is required and no Ollama installation is needed.

Cold Qwen loading requires at least 1.2 GiB available RAM; speech requires 750 MiB. Under memory pressure, only this application's idle model can be released. Active inference is never interrupted for reclamation and checks are repeated before loading. Models otherwise remain warm for up to 90 idle seconds. If memory is still insufficient, the operation stops with an explicit error.

With the verified assets already installed, stop an old JARVIS terminal with Ctrl+C and run this **machine-specific** command in normal PowerShell. It does not reinstall or download assets:

```powershell
& "$env:USERPROFILE\Documents\PortfolioRebuild-Private\envs\AI-Voice-Assistant\Scripts\python.exe" scripts/setup_assistant.py --verify-only --play-audio
```

Verification runs the real conversation model and speech in separate processes, releasing their native allocations between phases. It uses the unchanged private-storage guard, checks model hashes and plays one fixed British-voice sample using the current output device without changing volume. Physical microphone accuracy and whether the sample is audible require local confirmation. Close unused applications if the memory gate refuses; do not disable it.

## Tests and implementation

```powershell
python -m pytest -q
npm --prefix frontend ci
npm --prefix frontend test -- --run
npm --prefix frontend run build
# Optional production browser audit after installing a Playwright Chromium:
python scripts/check_premium.py
# Fixed-phrase real offline voice/STT check, no microphone or Windows actions:
python scripts/verify_voice.py
```

Use this project's isolated environment. `requirements-lock.txt` and `frontend/package-lock.json` record the tested versions. Browser checks own and close their test server; do not run them against a duplicate existing service. The legacy Streamlit application is retained at `python -m streamlit run app.py --server.address 127.0.0.1 --server.port 8505` with its original core untouched.

[API](docs/API.md) · [Architecture](docs/ARCHITECTURE.md) · [Voice and AI](docs/VOICE_AND_AI.md) · [Verification](docs/VERIFICATION.md) · [Workflow](docs/WORKFLOW.md) · [Notices](THIRD_PARTY_NOTICES.md)

### Actual interface gallery

| Conversation and actual telemetry | Explicit confirmation |
|---|---|
| ![Actual conversation](docs/screenshots/premium-conversation-desktop.png) | ![Unexecuted power preview](docs/screenshots/premium-confirmation-desktop.png) |

[Voice settings](docs/screenshots/premium-settings-desktop.png) · [Narrow screen](docs/screenshots/premium-mobile.png)

MIT application source. Third-party engines, packages and model weights retain their own licenses. No private recordings, conversations, credentials, model binaries or movie audio are included.
