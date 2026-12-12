export interface PlaybackEvents {
  started: (analyser: AnalyserNode) => void;
  stopped: () => void;
  blocked: () => void;
  ended: () => void;
}
/** One gesture-unlocked context for the session; no second media-element policy. */
export class Playback {
  private context?: AudioContext;
  private source?: AudioBufferSourceNode;
  private gain?: GainNode;
  private meter?: AnalyserNode;
  private buffer?: AudioBuffer;
  private generation = 0;
  private volume = 0.8;
  constructor(private events: PlaybackEvents) {}
  get playing() { return Boolean(this.source && this.context?.state === "running"); }
  /** Call synchronously in the originating click/submit, before any network await. */
  arm() {
    try {
      this.context ??= new AudioContext();
      if (this.context.state !== "running") void this.context.resume().catch(() => {});
    } catch { /* play() exposes the retry affordance */ }
  }
  private async runnable() {
    const ctx = this.context;
    if (!ctx || ctx.state === "closed") return false;
    if (ctx.state === "running") return true;
    let timer: ReturnType<typeof setTimeout> | undefined;
    try {
      await Promise.race([
        ctx.resume().catch(() => {}),
        new Promise<void>((resolve) => { timer = setTimeout(resolve, 400); }),
      ]);
    } finally { clearTimeout(timer); }
    return (ctx.state as AudioContextState) === "running";
  }
  async load(blob: Blob) {
    const generation = this.generation;
    // A response arriving without a successful gesture remains explicitly retryable.
    this.context ??= new AudioContext();
    const buffer = await this.context.decodeAudioData(await blob.arrayBuffer());
    if (generation !== this.generation) return;
    this.buffer = buffer;
    await this.play();
  }
  async play() {
    const generation = this.generation;
    if (!this.buffer || this.source) return;
    if (!(await this.runnable())) {
      if (generation === this.generation) this.events.blocked();
      return;
    }
    if (generation !== this.generation || !this.buffer || !this.context) return;
    const ctx = this.context;
    const source = ctx.createBufferSource();
    const gain = ctx.createGain();
    const meter = ctx.createAnalyser();
    source.buffer = this.buffer;
    gain.gain.value = this.volume;
    meter.fftSize = 256;
    source.connect(gain); gain.connect(meter); meter.connect(ctx.destination);
    this.source = source; this.gain = gain; this.meter = meter;
    source.onended = () => {
      if (this.source !== source) return;
      this.stop(); this.events.ended();
    };
    ctx.onstatechange = () => {
      if (this.source === source && ctx.state !== "running") {
        this.releaseSource(); this.events.stopped(); this.events.blocked();
      }
    };
    try {
      source.start();
      if (ctx.state === "running") this.events.started(meter);
    } catch (error) { this.releaseSource(); throw error; }
  }
  setVolume(value: number) {
    this.volume = value;
    if (this.gain) this.gain.gain.value = value;
  }
  private releaseSource() {
    if (this.source) {
      this.source.onended = null;
      try { this.source.stop(); } catch { /* already ended */ }
      this.source.disconnect();
    }
    this.gain?.disconnect(); this.meter?.disconnect();
    this.source = undefined; this.gain = undefined; this.meter = undefined;
    if (this.context) this.context.onstatechange = null;
  }
  stop() {
    this.generation++;
    this.releaseSource(); this.buffer = undefined;
    this.events.stopped();
  }
  dispose() { this.stop(); void this.context?.close(); this.context = undefined; }
}
