# AI Voice Assistant · Echo Desk

**Offline speech commands, straightforward answers and explicit action control.** Python, PocketSphinx, SpeechRecognition, pyttsx3 and Streamlit. Free local tools, CPU only.

> Rebuilt portfolio edition. Speech recognition uses an actual offline acoustic/language model. Responses use explicit intent rules and a small offline FAQ—not a general-purpose LLM. Unknown requests are identified rather than answered with invented facts.

![Actual application with a typed offline question](docs/screenshots/assistant-desktop.png)

## Features

- Browser microphone recording or WAV upload, English offline transcription and transcript review.
- Local text-to-speech using installed system voices, playable generated WAV response.
- Actual server time/date and a small clearly documented offline knowledge set.
- Only Calculator and Notepad launch requests; separate confirmation before any launch.
- Fixed HTTPS Google search with encoded query, separate confirmation and disclosure of external submission.
- No arbitrary shell commands, background listening, file deletion, account changes or remote execution.
- Source/time-labelled session history, CSV/JSON export and accessible typed fallback.
- Silence, truncation, format/duration, unavailable-model/voice and microphone-permission handling. No fake transcript/audio fallback.

## Windows setup

Python3.11 (tested), terminal in this folder:

```powershell
py -3.11 scripts/install.py --dev
& "$env:USERPROFILE/Documents/PortfolioRebuild-Private/envs/AI-Voice-Assistant/Scripts/python.exe" -m streamlit run app.py --server.address 127.0.0.1 --server.port 8505
```

The environment and owned temporary speech files remain outside OneDrive/GitHub. Optional override before setup and every run: `$env:PORTFOLIO_PRIVATE_ROOT = Join-Path $env:LOCALAPPDATA 'PortfolioRebuild-Private'`. Private directory ACL is verified before temporary speech output; unexpected grants fail closed. Do not bypass a storage error. Installer constraints: `requirements-lock.txt`.

Typed/time/FAQ functions need no cloud API. PocketSphinx English model is supplied by the installed packages; no paid key or remote speech service. Text-to-speech requires an installed working local voice (Windows SAPI through pyttsx3). Microphone permission/hardware/browser support are checked by the browser. **Ctrl+C** stops the local server; no background service or LAN listener.

## Try it

1. Type **what time is it** or **what is machine learning**, then Process reviewed command. Source is explicitly Typed input.
2. Voice input: confirm consent, record or upload16-bit PCM WAV (8–48kHz, mono/stereo,0.2–15seconds, ≤5MB). Transcribe offline.
3. Read the actual transcript. Switch to Assistant desk, edit if needed and Process reviewed command. Transcribing alone executes nothing.
4. Try **open calculator**. Read the prepared action and separately confirm if intended. No command arguments/files can be supplied. Acceptance by Windows does not prove a window became visible.
5. Try **search for Python tutorials**. Confirm only if you want to send that query to Google in your browser. External search results are not offline answers.
6. Generate local spoken response, then play the actual returned WAV. If voice/storage is unavailable, the app reports that and does not substitute audio.
7. Inspect/export local history. Review it before sharing; it can contain your commands. No raw audio in exports.

## Data and authority

History retains at most100session entries in memory, not a persistent database. The latest recorded clip/transcript/response audio remains in session memory until replaced/session closed. Temporary TTS WAV files are privately owned, bounded, read into memory and removed. Response text passes to the fixed20second worker on standard input, never process arguments. No password/token prompts or cloud speech fallback.

System application paths come from Windows' system-directory API and a two-item allowlist. Requests with negations, extra command arguments or compound shell syntax are unsupported; no shell interpretation occurs. A new/invalid command or new transcription attempt cancels previously prepared authority. Speech is not authentication.

## Tests

```powershell
python -m pytest -q
```

Use the isolated environment's Python. Direct dependencies: `python -m pip install -r requirements-dev.txt -c requirements-lock.txt`. Optional browser checks: `npm install`, `npx playwright install chromium`, `python scripts/check_browser.py`.

[Actual results and limits](docs/VERIFICATION.md) · [Architecture](docs/ARCHITECTURE.md) · [Workflow](docs/WORKFLOW.md) · [Data/model card](docs/DATA_CARD.md) · [Interview preparation](docs/INTERVIEW_PREP.md) · [Notices](THIRD_PARTY_NOTICES.md)

Real microphone recognition quality, audible playback and actual OS/browser launches require a consenting local operator; controlled adapter tests are not claimed as physical-device success. Accents/noise can be misrecognized. No general knowledge, medical/legal advice, speaker authentication, conversational LLM or unrestricted automation capability.

MIT source; dependencies/model notices retain their licenses. No personal voice recording or trained private model is bundled.
