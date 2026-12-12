import { useCallback, useEffect, useRef, useState } from "react";
import {
  Activity,
  ArrowDown,
  ArrowUpRight,
  AudioLines,
  Check,
  ChevronRight,
  Command,
  Cpu,
  Expand,
  Headphones,
  Keyboard,
  Mic,
  MicOff,
  Minus,
  Moon,
  Radio,
  Send,
  Settings2,
  ShieldCheck,
  Square,
  Terminal,
  Volume2,
  VolumeX,
  X,
} from "lucide-react";
import Core from "./Core";
import { Playback } from "./playback";
import type { CoreState } from "./Core";
import { getState, post, speech, transcribe } from "./api";
import type { State } from "./api";
import { classifySpeech, Microphone } from "./audio";
import type { CaptureMode } from "./audio";
const friendly: Record<CoreState, string> = {
  idle: "At your service",
  listening: "Listening to you",
  thinking: "Working on it",
  speaking: "Speaking",
  error: "Attention required",
  muted: "Voice muted",
  sleep: "Standing by",
};
const format = (n: unknown, suffix = "%") =>
  typeof n === "number" ? `${Math.round(n)}${suffix}` : "Unavailable";
export default function App() {
  const [data, setData] = useState<State>();
  const [error, setError] = useState("");
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [processing, setProcessing] = useState(false);
  const [micOn, setMicOn] = useState(false);
  const [mode, setMode] = useState<CaptureMode>("wake");
  const [sleep, setSleep] = useState(false);
  const [speaking, setSpeaking] = useState(false);
  const [muted, setMuted] = useState(false);
  const [speed, setSpeed] = useState(1);
  const [volume, setVolume] = useState(0.8);
  const [voice, setVoice] = useState("bm_george");
  const [timeout, setTimeoutValue] = useState(30);
  const [settings, setSettings] = useState(false);
  const [discover, setDiscover] = useState(false);
  const [consent, setConsent] = useState(false);
  const [captureChoice, setCaptureChoice] = useState<CaptureMode>("wake");
  const [recognized, setRecognized] = useState("");
  const [analyser, setAnalyser] = useState<AnalyserNode>();
  const [blocked, setBlocked] = useState(false);
  const [voiceNotice, setVoiceNotice] = useState("");
  const [clock, setClock] = useState(new Date());
  const mic = useRef<Microphone | undefined>(undefined);
  const playback = useRef<Playback | undefined>(undefined);
  const playGeneration = useRef(0);
  const active = useRef(true);
  const end = useRef<HTMLDivElement>(null);
  const live = useRef({
    mode,
    micOn,
    speaking,
    muted,
    timeout,
    data,
    busy,
    generating,
    processing,
    speed,
    volume,
    voice,
  });
  live.current = {
    mode,
    micOn,
    speaking,
    muted,
    timeout,
    data,
    busy,
    generating,
    processing,
    speed,
    volume,
    voice,
  };
  const deadline = useRef(0);
  const commandFlight = useRef(false);
  const dialogReturnFocus = useRef<HTMLElement | null>(null);
  const showError = useCallback((message: string) => {
    if (active.current) setError(message);
  }, []);
  const getPlayback = useCallback(() => {
    playback.current ??= new Playback({
      started: (meter) => {
        if (!active.current) return;
        mic.current?.reset();
        setSpeaking(true); setBlocked(false); setAnalyser(meter);
      },
      stopped: () => {
        if (!active.current) return;
        setSpeaking(false); setBlocked(false);
        mic.current?.reset(); setAnalyser(mic.current?.analyser);
      },
      blocked: () => { if (active.current) setBlocked(true); },
      ended: () => { deadline.current = Date.now() + live.current.timeout * 1000; },
    });
    return playback.current;
  }, []);
  const stopSpeech = useCallback(() => {
    playGeneration.current++;
    playback.current?.stop();
    setGenerating(false);
    setSpeaking(false); setBlocked(false);
    mic.current?.reset(); setAnalyser(mic.current?.analyser);
  }, []);
  const disableMic = useCallback(() => {
    mic.current?.stop();
    mic.current = undefined;
    setMicOn(false);
    if (!playback.current?.playing) setAnalyser(undefined);
    setSleep(false);
  }, []);
  const say = useCallback(
    async (answer: string) => {
      if (live.current.muted || !answer) return;
      stopSpeech();
      const generation = playGeneration.current;
      setGenerating(true);
      try {
        const preview =
          answer.length > 600 ? answer.slice(0, 597) + "…" : answer;
        setVoiceNotice(
          answer.length > 600
            ? "Voice preview: speaking the first 600 characters. The complete answer is in the conversation."
            : "",
        );
        const blob = await speech(
          preview,
          live.current.voice,
          live.current.speed,
        );
        if (
          !active.current ||
          generation !== playGeneration.current ||
          live.current.muted
        )
          return;
        await getPlayback().load(blob);
      } catch (e) {
        if (!active.current || generation !== playGeneration.current) return;
        showError(
          `Voice unavailable: ${e instanceof Error ? e.message : "local voice service failed"}`,
        );
      } finally {
        if (active.current && generation === playGeneration.current) setGenerating(false);
      }
    },
    [getPlayback, showError, stopSpeech],
  );
  const execute = useCallback(
    async (
      input: string,
      source = "typed",
      action?: "confirm" | "cancel",
      id?: string,
    ) => {
      if (source === "typed") getPlayback().arm();
      if (commandFlight.current) return;
      commandFlight.current = true;
      setBusy(true);
      setError("");
      stopSpeech();
      try {
        const next = action
          ? await post<State>(`/api/action/${action}`, { id })
          : await post<State>("/api/message", { text: input, source });
        if (!active.current) return;
        setData(next);
        if (source === "typed" && !action)
          setText((current) => (current.trim() === input ? "" : current));
        setMode("conversation");
        setSleep(false);
        deadline.current = Date.now() + live.current.timeout * 1000;
        if (next.reply?.text) void say(next.reply.text);
      } catch (e) {
        showError(
          e instanceof Error
            ? e.message
            : "The local assistant could not complete this request.",
        );
      } finally {
        commandFlight.current = false;
        if (active.current) setBusy(false);
      }
    },
    [getPlayback, say, showError, stopSpeech],
  );
  const onAudio = useCallback(
    async (blob: Blob) => {
      const wasOccupied = Boolean(
        commandFlight.current || live.current.busy || live.current.generating || playback.current?.playing,
      );
      const speechGeneration = playGeneration.current;
      const captureMode = live.current.mode;
      const pendingId = live.current.data?.pending_actions?.[0]?.id;
      const recognitionMode = wasOccupied ? "interrupt" : pendingId ? "confirmation"
        : captureMode === "wake" ? "wake" : "command";
      setProcessing(true);
      try {
      const result = await transcribe(blob, recognitionMode);
      if (!active.current || !mic.current) return;
      const command = classifySpeech(
        result.text,
        captureMode,
        wasOccupied || commandFlight.current || live.current.busy || live.current.generating || Boolean(playback.current?.playing) || speechGeneration !== playGeneration.current,
        pendingId,
      );
      if (command.type === "ignore") return;
      setRecognized(result.text);
      if (command.type === "stop") {
        stopSpeech();
        return;
      }
      if (command.type === "disable") {
        disableMic();
        return;
      }
      if (command.type === "sleep") {
        setMode("wake");
        setSleep(true);
        return;
      }
      if (command.type === "confirm" || command.type === "cancel") {
        await execute("", "offline_speech", command.type, command.id);
        return;
      }
      setSleep(false);
      setMode("conversation");
      deadline.current = Date.now() + live.current.timeout * 1000;
      if (command.text) await execute(command.text, "offline_speech");
      else await execute("hello", "offline_speech");
      if (captureMode === "push") disableMic();
      } finally { if (active.current) setProcessing(false); }
    },
    [execute, stopSpeech, disableMic],
  );
  async function enableMic(choice: CaptureMode) {
    getPlayback().arm();
    setConsent(false);
    disableMic();
    setError("");
    setMode(choice);
    setSleep(false);
    const device = new Microphone(onAudio, showError, () => {
      if (mic.current !== device) return;
      mic.current = undefined; setMicOn(false); setSleep(false);
      if (!playback.current?.playing) setAnalyser(undefined);
    });
    mic.current = device;
    try {
      await device.start();
      if (mic.current !== device) return;
      setMicOn(true);
      if (!playback.current?.playing) setAnalyser(device.analyser);
      deadline.current = Date.now() + live.current.timeout * 1000;
    } catch (e) {
      mic.current = undefined;
      showError(
        `Microphone unavailable: ${e instanceof Error ? e.message : "access denied"}. Typed commands still work.`,
      );
    }
  }
  useEffect(() => {
    active.current = true;
    void getState()
      .then((s) => {
        if (active.current) setData(s);
      })
      .catch((e) => showError(`Cannot connect to JARVIS: ${e.message}`));
    const refresh = window.setInterval(() => {
      void getState()
        .then((s) => {
          if (active.current && !commandFlight.current) setData(s);
        })
        .catch(() => {
          /* avoid erasing an actionable command error during polling */
        });
    }, 10000);
    const tick = window.setInterval(() => {
      setClock(new Date());
      if (
        live.current.micOn &&
        live.current.mode === "conversation" &&
        !live.current.speaking &&
        !live.current.busy &&
        !live.current.generating &&
        !live.current.processing &&
        Date.now() > deadline.current
      ) {
        setMode("wake");
        setSleep(true);
      }
    }, 1000);
    return () => {
      active.current = false;
      clearInterval(refresh);
      clearInterval(tick);
      mic.current?.stop();
      mic.current = undefined;
      playback.current?.dispose();
      playback.current = undefined;
    };
  }, [showError]);
  useEffect(() => {
    end.current?.scrollIntoView?.({
      behavior: matchMedia("(prefers-reduced-motion: reduce)").matches
        ? "instant"
        : "smooth",
      block: "nearest",
    });
  }, [data?.messages.length, busy]);
  useEffect(() => {
    getPlayback().setVolume(volume);
  }, [getPlayback, volume]);
  useEffect(() => {
    if (!settings && !consent) return;
    const previous = dialogReturnFocus.current;
    const keyboard = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setSettings(false);
        setConsent(false);
        return;
      }
      if (event.key !== "Tab") return;
      const dialog = document.querySelector('[role="dialog"]');
      const items = dialog?.querySelectorAll<HTMLElement>(
        "button:not(:disabled),select,input,a[href]",
      );
      if (!items?.length) return;
      const first = items[0],
        last = items[items.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    };
    document.addEventListener("keydown", keyboard);
    return () => {
      document.removeEventListener("keydown", keyboard);
      previous?.focus();
    };
  }, [settings, consent]);
  const state: CoreState = error
    ? "error"
    : busy || generating || processing
      ? "thinking"
      : speaking
        ? "speaking"
        : muted
          ? "muted"
          : sleep
            ? "sleep"
            : micOn
              ? "listening"
              : "idle";
  const configuredVoices = data?.voice?.voices;
  const voices: { id: string; name?: string; label?: string }[] = Array.isArray(
    configuredVoices,
  )
    ? (configuredVoices as { id: string; name?: string; label?: string }[])
    : configuredVoices && typeof configuredVoices === "object"
      ? Object.entries(configuredVoices).map(([id, name]) => ({
          id,
          name: String(name),
        }))
      : [{ id: "bm_george", name: "George · British male" }];
  const quick = [
    {
      label: "Open an application",
      command: "Open calculator",
      icon: Terminal,
      detail: "Allowlisted Windows apps",
    },
    {
      label: "A little clarity",
      command: "What is artificial intelligence?",
      icon: Command,
      detail: "Ask your local intelligence",
    },
    {
      label: "System check",
      command: "How much battery is remaining?",
      icon: Activity,
      detail: "Your actual device status",
    },
    {
      label: "Make time",
      command: "Set a timer for 5 minutes",
      icon: Radio,
      detail: "Local timers & reminders",
    },
  ];
  return (
    <div className="app-shell">
      <a className="skip-link" href="#command-input">
        Skip to command input
      </a>
      <aside className="rail">
        <a href="#main" className="monogram" aria-label="JARVIS home">
          J<span>·</span>
        </a>
        <div className="rail-line" />
        <button
          className={!discover ? "rail-button active" : "rail-button"}
          onClick={() => setDiscover(false)}
          aria-label="Assistant workspace"
        >
          <AudioLines size={21} />
        </button>
        <button
          className={discover ? "rail-button active" : "rail-button"}
          onClick={() => setDiscover((x) => !x)}
          aria-label="Discover supported commands"
          aria-pressed={discover}
        >
          <Command size={20} />
        </button>
        <button
          className={settings ? "rail-button active" : "rail-button"}
          onClick={(event) => {
            dialogReturnFocus.current = event.currentTarget;
            setSettings((x) => !x);
          }}
          aria-label="Voice and privacy settings"
          aria-pressed={settings}
        >
          <Settings2 size={20} />
        </button>
        <div className="rail-bottom">
          <ShieldCheck size={20} />
          <span>LOCAL</span>
        </div>
      </aside>
      <main id="main">
        <header className="topbar">
          <div className="brand">
            JARVIS<span>PERSONAL INTELLIGENCE</span>
          </div>
          <div className="top-status">
            <i className={data ? "status-dot" : "status-dot offline"} />
            {data ? "LOCAL CONNECTION" : "CONNECTING"}
            <span className="header-divider" />
            <time>
              {clock.toLocaleTimeString([], {
                hour: "2-digit",
                minute: "2-digit",
                hour12: false,
              })}
            </time>
            <button
              className="icon-button"
              title="Toggle full screen"
              aria-label="Toggle full screen"
              onClick={() => {
                void (
                  document.fullscreenElement
                    ? document.exitFullscreen()
                    : document.documentElement.requestFullscreen()
                ).catch(() =>
                  showError("Full screen is unavailable in this browser."),
                );
              }}
            >
              <Expand size={17} />
            </button>
          </div>
        </header>
        <div className="workspace">
          <section className="command-deck">
            <div className="eyebrow">
              <span />
              YOUR PERSONAL COMMAND ENVIRONMENT
            </div>
            <h1>
              Intelligence,
              <br />
              <em>within reach.</em>
            </h1>
            <p className="intro">
              A thought. A question. A command.
              <br />
              Your world, a little more connected.
            </p>
            <div className="session-label">
              <span className="tiny-line" /> SESSION /{" "}
              {clock
                .toLocaleDateString([], {
                  day: "2-digit",
                  month: "short",
                  year: "numeric",
                })
                .toUpperCase()}
            </div>
            <div className="system-panel">
              <div className="panel-heading">
                <span>
                  <Cpu size={15} /> SYSTEM TELEMETRY
                </span>
                <span className="live-tag">{data ? "LIVE" : "OFFLINE"}</span>
              </div>
              <Metric label="CPU load" value={data?.system.cpu_percent} />
              <Metric label="Memory" value={data?.system.memory_percent} />
              <div className="system-bottom">
                <span>BATTERY</span>
                <strong>
                  {format(data?.system.battery_percent)}
                  {data?.system.battery_plugged ? " · AC" : ""}
                </strong>
              </div>
              <div className="system-note">
                {data?.system.platform ||
                  "Local device information appears after connection."}
                {data?.system.observed_at && (
                  <>
                    <br />
                    Actual local host ·{" "}
                    {new Date(data.system.observed_at).toLocaleTimeString()}
                  </>
                )}
              </div>
            </div>
            <div className="privacy-foot">
              <ShieldCheck size={17} />
              <span>
                Local speech processing.
                <br />
                <strong>Your audio stays on this device.</strong>
              </span>
            </div>
          </section>
          <section className="core-stage" aria-label="Assistant control">
            <div className="orbit-label orbit-left">
              NEURAL INTERFACE <span>01</span>
            </div>
            <div className="orbit-label orbit-right">
              VOICE LINK <span>{micOn ? "ACTIVE" : "DISABLED"}</span>
            </div>
            <Core state={state} analyser={analyser} />
            <div className="core-name">
              J<span>A</span>R<span>V</span>I<span>S</span>
            </div>
            <div className={`state-display ${state}`} role="status">
              <span />
              {friendly[state]}
            </div>
            <p className="core-hint">
              {micOn
                ? mode === "wake"
                  ? "Say “Hey JARVIS” to begin"
                  : mode === "push"
                    ? "Speak a command. Silence sends it."
                    : "Conversation open · no wake word needed"
                : "Enable your microphone, or type a command below"}
            </p>
            <div className="core-controls">
              <button
                className={`mic-button ${micOn ? "enabled" : ""}`}
                aria-label={micOn ? "Disable microphone" : "Enable microphone"}
                onClick={() => {
                  if (micOn) disableMic();
                  else {
                    setCaptureChoice("wake");
                    dialogReturnFocus.current =
                      document.activeElement as HTMLElement | null;
                    setConsent(true);
                  }
                }}
              >
                {micOn ? <Mic size={24} /> : <MicOff size={24} />}
              </button>
              <button
                className="quiet-button"
                onClick={() => {
                  if (micOn) {
                    void mic.current?.flush().finally(disableMic);
                  } else {
                    setCaptureChoice("push");
                    dialogReturnFocus.current =
                      document.activeElement as HTMLElement | null;
                    setConsent(true);
                  }
                }}
              >
                <Keyboard size={16} />
                {micOn && mode === "push" ? "Finish recording" : "Push to talk"}
              </button>
              <button
                className="icon-button"
                title={muted ? "Unmute voice" : "Mute voice"}
                aria-label={muted ? "Unmute voice" : "Mute voice"}
                onClick={() => {
                  setMuted((x) => !x);
                  if (!muted) stopSpeech();
                }}
              >
                {muted ? <VolumeX size={19} /> : <Volume2 size={19} />}
              </button>
              <button
                className="icon-button"
                aria-label="Stop speaking"
                title="Stop speaking"
                onClick={stopSpeech}
              >
                <Square size={16} />
              </button>
            </div>
            <div className="audio-policy">
              <Headphones size={13} /> Echo cancellation active · headphones
              recommended for interruption
            </div>
          </section>
          <section className="conversation-panel">
            <div className="conversation-heading">
              <div>
                <span className="eyebrow">CONVERSATION</span>
                <h2>A space to think.</h2>
              </div>
              <span className="conversation-count">
                {String(data?.messages.length || 0).padStart(2, "0")}
              </span>
            </div>
            <div className="messages" aria-live="polite" aria-busy={busy || generating || processing}>
              {!data?.messages.length && (
                <div className="empty-conversation">
                  <div className="small-orb" />
                  <span>HELLO, RAFEEK.</span>
                  <h3>What’s on your mind?</h3>
                  <p>
                    Ask a question, launch a supported app, or let’s make a
                    little space in your day.
                  </p>
                  <button
                    onClick={() => {
                      setText("What can you do?");
                      document.getElementById("command-input")?.focus();
                    }}
                  >
                    Explore what’s possible <ArrowUpRight size={15} />
                  </button>
                </div>
              )}
              {data?.messages.map((m, i) => (
                <article className={`message ${m.role}`} key={m.id || i}>
                  <div className="message-meta">
                    <span>{m.role === "assistant" ? "JARVIS" : "YOU"}</span>
                    <span>
                      {m.source === "offline_speech"
                        ? "VOICE"
                        : m.role === "user"
                          ? "TYPED"
                          : m.intent?.replaceAll("_", " ")}
                    </span>
                  </div>
                  <p>{m.text}</p>
                </article>
              ))}
              {(busy || generating || processing) && (
                <div className="working-message">
                  <span /> {generating ? "Generating voice…" : "Processing locally…"}
                </div>
              )}
              <div ref={end} />
            </div>
            {recognized && (
              <div className="recognized">
                <Mic size={12} />
                <span>Heard: {recognized}</span>
              </div>
            )}
            <div className="conversation-footer">
              <span>
                <ShieldCheck size={12} /> SESSION MEMORY
              </span>
              <a href="/api/history.json" download>
                Export <ArrowDown size={12} />
              </a>
            </div>
          </section>
        </div>
        {error && (
          <div className="error-banner" role="alert">
            <span>{error}</span>
            <button
              className="icon-button"
              aria-label="Dismiss error"
              onClick={() => setError("")}
            >
              <X size={16} />
            </button>
          </div>
        )}
        {voiceNotice && (
          <div className="playback-notice" role="status">
            {voiceNotice}
            <button onClick={() => setVoiceNotice("")}>Dismiss</button>
          </div>
        )}
        {Boolean(data?.timers?.length) && (
          <section className="session-timers" aria-label="Session timers">
            <h2>Session timers</h2>
            <p>Local session only · updated every 10 seconds</p>
            {data!.timers!.map((timer) => (
              <div key={timer.id} role={timer.done ? "status" : undefined}>
                <strong>{timer.label}</strong>{" "}
                {timer.done
                  ? "Complete"
                  : `${timer.remaining_seconds} seconds remaining`}
              </div>
            ))}
          </section>
        )}
        {data?.pending_actions?.map((p) => (
          <div className="confirmation" key={p.id}>
            <ShieldCheck size={20} />
            <div>
              <strong>Confirm this action</strong>
              <p>{p.label}</p>
              <small>
                Say exactly “confirm” or “cancel”, or choose below. Applies only
                to this pending action.
              </small>
            </div>
            <button
              disabled={busy}
              className="confirm-button"
              onClick={() => void execute("", "typed", "confirm", p.id)}
            >
              <Check size={16} /> Confirm
            </button>
            <button
              disabled={busy}
              onClick={() => void execute("", "typed", "cancel", p.id)}
            >
              Cancel
            </button>
          </div>
        ))}
        {blocked && (
          <div className="playback-notice">
            Your browser needs a gesture to play the response.
            <button
              onClick={() => {
                const player = getPlayback();
                player.arm();
                void player.play().catch(() => showError("Playback failed. Check your browser audio settings."));
              }}
            >
              Play response <Volume2 size={15} />
            </button>
            <button onClick={stopSpeech}>Dismiss</button>
          </div>
        )}
        <section className="lower-deck">
          <div className="lower-title">
            <span className="eyebrow">
              {discover ? "SUPPORTED COMMANDS" : "A FEW PLACES TO START"}
            </span>
            <button onClick={() => setDiscover((x) => !x)}>
              {discover ? "Close discovery" : "Command library"}{" "}
              <ChevronRight size={14} />
            </button>
          </div>
          <div className="quick-grid">
            {quick.map((q) => (
              <button
                className="quick-command"
                key={q.label}
                onClick={() => {
                  setText(q.command);
                  document.getElementById("command-input")?.focus();
                }}
              >
                <q.icon size={18} />
                <span>
                  <strong>{q.label}</strong>
                  <small>{q.detail}</small>
                </span>
                <ArrowUpRight size={14} />
              </button>
            ))}
          </div>
          {discover && (
            <div className="discovery-panel">
              <p>
                Available applications:{" "}
                {Object.entries(data?.capabilities.apps || {})
                  .filter(([, available]) => available)
                  .map(([app]) => app)
                  .join(" · ") || "No installed applications reported yet."}
              </p>
              <p>
                Try “What time is it?”, “Set a timer for 5 minutes”, or “Search
                Google for Python documentation”. Capability availability is
                checked by the local service. Sensitive actions require explicit
                confirmation.
              </p>
              <p>
                Voice controls: “Hey JARVIS” · “Go to sleep” · “Stop listening”
                · “Stop JARVIS” during playback. Sleep keeps the microphone on
                for the wake phrase. Stop listening releases the microphone.
              </p>
              <button
                onClick={() => {
                  setMode("wake");
                  setSleep(true);
                }}
              >
                <Moon size={15} /> Sleep / wake phrase only
              </button>
              <button onClick={disableMic}>
                <MicOff size={15} /> Stop listening
              </button>
              <a href="/api/history.csv" download>
                Export activity CSV
              </a>
            </div>
          )}
          <form
            className="command-form"
            onSubmit={(e) => {
              e.preventDefault();
              if (text.trim() && !busy) {
                void execute(text.trim());
              }
            }}
          >
            <span className="input-prefix">⌘</span>
            <label className="sr-only" htmlFor="command-input">
              Message JARVIS
            </label>
            <input
              id="command-input"
              value={text}
              onChange={(e) => setText(e.target.value)}
              placeholder="Ask anything. Or make something happen."
              maxLength={300}
              autoComplete="off"
            />
            <span className="keyboard-hint">ENTER ↵</span>
            <button
              type="submit"
              disabled={busy || !text.trim() || !data}
              aria-label="Send command"
            >
              <Send size={18} />
            </button>
          </form>
          <div className="bottom-meta">
            <span>
              <span className={micOn ? "status-dot" : "status-dot offline"} />
              {micOn ? "MICROPHONE ON · LOCAL RECOGNITION" : "MICROPHONE OFF"}
            </span>
            <span>
              JARVIS / PERSONAL INTELLIGENCE <Minus size={12} /> BUILT TO
              ASSIST.
            </span>
          </div>
        </section>
      </main>
      {settings && (
        <div className="modal-backdrop" onClick={() => setSettings(false)}>
          <section
            className="settings-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="settings-title"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="modal-heading">
              <div>
                <span className="eyebrow">PERSONALIZE YOUR ASSISTANT</span>
                <h2 id="settings-title">Voice & privacy</h2>
              </div>
              <button
                className="icon-button"
                autoFocus
                onClick={() => setSettings(false)}
                aria-label="Close settings"
              >
                <X />
              </button>
            </div>
            <label>
              Voice
              <select value={voice} onChange={(e) => setVoice(e.target.value)}>
                {voices.map((v) => (
                  <option key={v.id} value={v.id}>
                    {v.name || v.label || v.id}
                  </option>
                ))}
              </select>
            </label>
            <label htmlFor="voice-speed">
              Speaking speed{" "}
              <output>
                {voice === "system" ? "System default" : `${speed.toFixed(2)}×`}
              </output>
              <input
                id="voice-speed"
                disabled={voice === "system"}
                title={
                  voice === "system"
                    ? "Installed fallback uses its fixed system speech rate; choose a British neural voice to adjust speed."
                    : undefined
                }
                type="range"
                min="0.75"
                max="1.3"
                step="0.05"
                value={speed}
                onChange={(e) => setSpeed(Number(e.target.value))}
              />
            </label>
            <label htmlFor="voice-volume">
              Playback volume <output>{Math.round(volume * 100)}%</output>
              <input
                id="voice-volume"
                type="range"
                min="0"
                max="1"
                step="0.05"
                value={volume}
                onChange={(e) => setVolume(Number(e.target.value))}
              />
            </label>
            <label>
              Follow-up window
              <select
                value={timeout}
                onChange={(e) => setTimeoutValue(Number(e.target.value))}
              >
                <option value="15">15 seconds</option>
                <option value="30">30 seconds</option>
                <option value="60">60 seconds</option>
                <option value="120">2 minutes</option>
              </select>
            </label>
            <div className="privacy-box">
              <ShieldCheck size={20} />
              <p>
                Audio is captured only after permission and sent to your local
                speech service. Utterances are limited to 10 seconds and are not
                stored by this interface. During voice playback, only an exact
                stop phrase can trigger a response. Use headphones for reliable
                interruption.
              </p>
            </div>
            <button
              className="wide-button"
              onClick={() => {
                disableMic();
                stopSpeech();
                setSettings(false);
              }}
            >
              <MicOff size={16} /> Stop all audio & release microphone
            </button>
          </section>
        </div>
      )}
      {consent && (
        <div className="modal-backdrop">
          <section
            className="settings-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="consent-title"
          >
            <span className="eyebrow">YOU’RE IN CONTROL</span>
            <h2 id="consent-title">Give JARVIS a voice link.</h2>
            <p>
              Your browser will ask for microphone permission. Audio goes only
              to the local service on this laptop for offline recognition.
            </p>
            <p>
              {captureChoice === "wake"
                ? "Hands-free mode continuously listens for “Hey JARVIS”. Follow-up commands work during the conversation window."
                : "Push-to-talk captures one command and turns off after transcription."}{" "}
              Say “Stop listening” or use the microphone button to release
              access.
            </p>
            <div className="privacy-box">
              <Headphones size={20} />
              <p>
                Headphones help prevent speaker echo. While speaking, JARVIS
                listens only for an exact “Stop JARVIS” phrase.
              </p>
            </div>
            <div className="modal-actions">
              <button autoFocus onClick={() => setConsent(false)}>
                Keep typing
              </button>
              <button
                className="confirm-button"
                onClick={() => void enableMic(captureChoice)}
              >
                <Mic size={16} /> Enable microphone
              </button>
            </div>
          </section>
        </div>
      )}
    </div>
  );
}
function Metric({ label, value }: { label: string; value: unknown }) {
  return (
    <div className="metric">
      <div>
        <span>{label}</span>
        <strong>{format(value)}</strong>
      </div>
      <div className="meter-track">
        <span
          style={{
            width:
              typeof value === "number"
                ? `${Math.max(0, Math.min(100, value))}%`
                : "0%",
          }}
        />
      </div>
    </div>
  );
}
