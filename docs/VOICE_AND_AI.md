# Voice and conversational intelligence

## Offline British speech

Selected: [kokoro-onnx](https://github.com/thewh1teagle/kokoro-onnx), MIT wrapper; [Kokoro-82M weights](https://huggingface.co/hexgrad/Kokoro-82M), Apache-2.0. British male George (`bm_george`) and Lewis (`bm_lewis`) are model voice choices, not the movie actor or unauthorized movie audio. The public pinned int8 model is 114,119,327 bytes; voices archive 28,214,398 bytes. Setup verifies their upstream SHA-256 before use. No model assets are committed.

The alternative [current Piper engine](https://github.com/OHF-Voice/piper1-gpl/blob/main/docs/LICENSING.md) is GPL-3.0-or-later and voice licenses vary. Kokoro was chosen for available British voices, public Apache model licensing and CPU ONNX deployment; this is not a measured subjective quality comparison. Kokoro's phonemizer/eSpeak dependencies have their own GPL licenses; see notices. No actor cloning or movie dialogue.

Install once from a normal Windows terminal after application setup:

```powershell
& "$env:USERPROFILE/Documents/PortfolioRebuild-Private/envs/AI-Voice-Assistant/Scripts/python.exe" scripts/setup_voice.py
```

Interrupted assets remain intact. If setup finds an incomplete `.download`, inspect it first. `scripts/setup_voice.py --repair-incomplete` preserves it with a unique diagnostic suffix before fetching a new bounded, verified copy. An already complete, matching partial can be safely promoted. Existing mismatched final assets are never overwritten. A single-writer lock rejects concurrent setup; a stale lock requires inspecting its recorded PID, not automatic deletion. Do not weaken the strict private-storage guard.

The warm worker preloads in the background, uses two CPU threads, serves one bounded request at a time and releases memory after 90 idle seconds. Missing resources/voices are errors, never prerecorded substitutes. Eight public common replies may be cached in RAM for 90 seconds, bounded to 8MiB; private/dynamic replies are not cached. Neural speed 0.75–1.30; playback volume/mute/stop apply in the browser. The explicit installed-system fallback uses the existing fixed system rate. Long answers retain complete text and explicitly label the first-600-character voice preview.

## Measured results

The consenting operator ran the supported fixed-utterance verification in normal PowerShell with private ACL validation intact. Initial cold synthesis: 15.03s, 1.503s audio, 24kHz, 273.83MiB sampled parent/child peak. Warm-worker run: cold 12.541s, warm 9.376s, 1.493s audio, 418.57MiB sampled peak. Both offline recognitions returned `what time is it`. Same model/voice/speed/fixed phrase; separate runs under uncontrolled host load are not a universal speedup benchmark. Synthesis remains slower than playback for this short phrase. Physical microphone/audible playback were not tested. No streaming or near-real-time claim.

## Hands-free operation

Initial explicit consent plus browser permission is required. Browser PCM chunks go only to the loopback offline PocketSphinx recognizer; raw audio is not saved. Wake phrase is recognized from bounded utterances, rather than a dedicated always-on low-power wake model. Say “Hey JARVIS” followed by a command; follow-ups use a configurable 15/30/60/120-second conversation window. “Go to sleep” returns to wake-only listening; “Stop listening” releases tracks. Push-to-talk captures a command once. These routes have deterministic and browser-control tests; physical microphone reliability remains unverified.

During actual audio playback, recognized speech can only stop playback through an exact stop phrase; it cannot issue new system actions. Headphones/echo cancellation are recommended. Recognition has latency and speaker echo is not speaker authentication. “Confirm”/“cancel” applies only to the existing expiring action ID via a separate endpoint. New unrelated input invalidates authority.

## Answers and optional LLM

Time, arithmetic, CPU/RAM/battery/home-volume storage readings and timestamps are grounded in actual local data. Missing metrics are explicit. Authored offline explanations cover the original FAQ plus SQL, Python collections and database indexes, with limited subject-based follow-ups. These notes are labelled; they are not general-purpose generated intelligence.

The optional Ollama adapter connects only to 127.0.0.1:11434, with at least 4GiB verified available RAM, 2048 context tokens, 220 output tokens, six bounded history messages and 30-second read timeout. It never interprets output as commands. No Ollama installation/model/server/configuration was changed during this upgrade. On this host, 7.31GiB usable RAM and 1.64GiB available at preflight did not meet that gate. Actual local-LLM inference remains unverified; failures/disabled mode retain offline functions.

For a later resource-appropriate trial, [Qwen2.5 0.5B Q4_K_M](https://ollama.com/library/qwen2.5:0.5b) is published as approximately 398MB with Apache-2.0 licensing. Download size is not runtime RAM. If already installed and adequate memory is available, set `$env:JARVIS_OLLAMA_MODEL = 'qwen2.5:0.5b'` before starting this application. Do not alter another project's Ollama configuration. A small model can be wrong; generated answers are not retrieved/current facts. Current-information searches require explicit confirmation and open fixed Google/YouTube pages; this app does not fabricate or summarize unqueried web results.
