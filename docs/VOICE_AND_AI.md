# Voice and conversational intelligence

## Offline British speech

Selected: [kokoro-onnx](https://github.com/thewh1teagle/kokoro-onnx), MIT wrapper; [Kokoro-82M weights](https://huggingface.co/hexgrad/Kokoro-82M), Apache-2.0. British male George (`bm_george`) and Lewis (`bm_lewis`) are model voice choices, not the movie actor or unauthorized movie audio. The public pinned int8 model is 114,119,327 bytes; voices archive 28,214,398 bytes. Setup verifies their upstream SHA-256 before use. No model assets are committed.

The alternative [current Piper engine](https://github.com/OHF-Voice/piper1-gpl/blob/main/docs/LICENSING.md) is GPL-3.0-or-later and voice licenses vary. Kokoro was chosen for available British voices, public Apache model licensing and CPU ONNX deployment; this is not a measured subjective quality comparison. Kokoro's phonemizer/eSpeak dependencies have their own GPL licenses; see notices. No actor cloning or movie dialogue.

Install once from a normal Windows terminal after application setup:

```powershell
& "$env:USERPROFILE/Documents/PortfolioRebuild-Private/envs/AI-Voice-Assistant/Scripts/python.exe" scripts/setup_voice.py
```

Interrupted assets remain intact. If setup finds an incomplete `.download`, inspect it first. `scripts/setup_voice.py --repair-incomplete` preserves it with a unique diagnostic suffix before fetching a new bounded, verified copy. An already complete, matching partial can be safely promoted. Existing mismatched final assets are never overwritten. A single-writer lock rejects concurrent setup; a stale lock requires inspecting its recorded PID, not automatic deletion. Do not weaken the strict private-storage guard.

The warm worker preloads in the background, uses four CPU threads for the verified original fp32 checkpoint (two for the retained int8 fallback), serves one bounded request at a time and releases memory after 90 idle seconds. Missing resources/voices are errors, never prerecorded substitutes. Eight public common replies may be cached in RAM for 90 seconds, bounded to 8MiB; private/dynamic replies are not cached. Neural speed 0.75–1.30; playback volume/mute/stop apply in the browser. The explicit installed-system fallback uses the existing fixed system rate. Long answers retain complete text and explicitly label the first-600-character voice preview.

## Measured results

The consenting operator ran the supported fixed-utterance verification in normal PowerShell with private ACL validation intact. Initial cold synthesis: 15.03s, 1.503s audio, 24kHz, 273.83MiB sampled parent/child peak. Warm-worker run: cold 12.541s, warm 9.376s, 1.493s audio, 418.57MiB sampled peak. Both offline recognitions returned `what time is it`. Same model/voice/speed/fixed phrase; separate runs under uncontrolled host load are not a universal speedup benchmark. Synthesis remains slower than playback for this short phrase. Physical microphone/audible playback were not tested. No streaming or near-real-time claim.

## Hands-free operation

Initial explicit consent plus browser permission is required. Browser PCM chunks go only to the loopback offline PocketSphinx recognizer; raw audio is not saved. Wake phrase is recognized from bounded utterances, rather than a dedicated always-on low-power wake model. Say “Hey JARVIS” followed by a command; follow-ups use a configurable 15/30/60/120-second conversation window. “Go to sleep” returns to wake-only listening; “Stop listening” releases tracks. Push-to-talk captures a command once. These routes have deterministic and browser-control tests; physical microphone reliability remains unverified.

During actual audio playback, recognized speech can only stop playback through an exact stop phrase; it cannot issue new system actions. Headphones/echo cancellation are recommended. Recognition has latency and speaker echo is not speaker authentication. “Confirm”/“cancel” applies only to the existing expiring action ID via a separate endpoint. New unrelated input invalidates authority.

## Local generated answers

The pinned official Qwen2.5-0.5B-Instruct Q4_K_M asset (491,400,032 bytes) runs locally using CPU llama.cpp, fixed ChatML formatting, 1,024 context tokens, 120 output tokens and six bounded history entries. No tools or model-generated commands are executed. Cold loading requires 1.2 GiB available RAM; an already loaded model unloads below 300 MiB. Speech requires 750 MiB. Only idle owned resources can be reclaimed to make room; active requests are not interrupted. See [memory verification](MEMORY_VERIFICATION.md).

Model answers are labelled and may be inaccurate. Grounded time, arithmetic and actual CPU/RAM/battery/storage readings retain their deterministic routes and timestamps. Missing measurements remain explicit. If the model is unavailable, clearly labelled authored fallback answers remain available. Web searches open a confirmed fixed provider URL; the assistant does not pretend to read current pages.

The older optional Ollama adapter remains disabled unless explicitly configured, retains its separate 4 GiB gate and fixed-loopback restriction, and was not installed or changed. The new local model needs no Ollama service.

## Current actual verification

The operator confirmed the private installed Qwen model, offline recognizer and audible British voice all worked. Voice generation took 6.351 seconds in that run. Sequential verification releases Qwen native allocations before speech and releases the speech child before recognition. Run `scripts/setup_assistant.py --verify-only --play-audio` with the existing private environment; this never reinstalls assets. Physical microphone reliability, acoustic echo and real Windows actions still need local checks.

The earlier measured int8 results above remain historical. The official original Kokoro v1 fp32 checkpoint uses the same British voice and speed; it was selected after actual CPU comparison. No model was retrained and no voice was cloned. No real-time or sentence-streaming guarantee is made. The browser unlocks its one Web Audio context during a gesture, before awaiting network generation, and exposes Play response if the browser still blocks playback. Its analyser follows actual audio, not fabricated activity.


## Unresolved operator finding

The operator confirmed JARVIS opens and the British-voice sample is audible, but **the microphone wake phrase does not trigger a response**. This remains unresolved and is intentionally deferred at the operator's request. Actual generated-clip keyword tests do not establish real-microphone wake functionality. No further microphone changes were made after this finding; conversational microphone input, verbal action confirmation and real Windows effects must not be reported as physically verified.
