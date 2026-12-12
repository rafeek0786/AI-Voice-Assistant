/** Uncompressed mono PCM. Samples never leave the local /api/transcribe service. */
export function encodeWav(samples: Float32Array, rate: number): Blob {
  const buffer = new ArrayBuffer(44 + samples.length * 2),
    v = new DataView(buffer);
  const put = (at: number, s: string) => {
    for (let i = 0; i < s.length; i++) v.setUint8(at + i, s.charCodeAt(i));
  };
  put(0, "RIFF");
  v.setUint32(4, 36 + samples.length * 2, true);
  put(8, "WAVE");
  put(12, "fmt ");
  v.setUint32(16, 16, true);
  v.setUint16(20, 1, true);
  v.setUint16(22, 1, true);
  v.setUint32(24, rate, true);
  v.setUint32(28, rate * 2, true);
  v.setUint16(32, 2, true);
  v.setUint16(34, 16, true);
  put(36, "data");
  v.setUint32(40, samples.length * 2, true);
  for (let i = 0; i < samples.length; i++) {
    const x = Math.max(-1, Math.min(1, samples[i]));
    v.setInt16(44 + i * 2, x < 0 ? x * 32768 : x * 32767, true);
  }
  return new Blob([buffer], { type: "audio/wav" });
}
export type CaptureMode = "wake" | "conversation" | "push";
export function classifySpeech(
  text: string,
  mode: CaptureMode,
  playing: boolean,
  pendingId?: string,
): {
  type:
    "ignore" | "stop" | "sleep" | "disable" | "confirm" | "cancel" | "message";
  text?: string;
  id?: string;
} {
  const clean = text
    .toLowerCase()
    .trim()
    .replace(/[.!?,]+$/g, "");
  if (!clean) return { type: "ignore" };
  if (/^(?:stop jarvis|jarvis stop|hey stop jarvis|hey jarvis stop|stop speaking|stop talking|be quiet|quiet|cancel speech|stop)$/.test(clean)) return {type: "stop"};
  if (playing) return {type: "ignore"};
  if (/^(?:hey jarvis[, ]*)?(?:go to sleep|sleep jarvis)$/.test(clean))
    return { type: "sleep" };
  if (/^(?:hey jarvis[, ]*)?stop listening$/.test(clean))
    return { type: "disable" };
  if (pendingId && clean === "confirm")
    return { type: "confirm", id: pendingId };
  if (pendingId && clean === "cancel") return { type: "cancel", id: pendingId };
  const wake = /^(?:hey|hi) jarvis\b[,\s]*/i;
  if (mode === "wake" && !wake.test(text)) return { type: "ignore" };
  const command = /^(?:hey|hi) jarvis[.!?,\s]*$/i.test(text.trim())
    ? "" : text.replace(wake, "").trim();
  return { type: "message", text: command };
}
export class Microphone {
  context?: AudioContext;
  analyser?: AnalyserNode;
  private stream?: MediaStream;
  private source?: MediaStreamAudioSourceNode;
  private processor?: ScriptProcessorNode;
  private sink?: GainNode;
  private chunks: Float32Array[] = [];
  private count = 0;
  private voiced = false;
  private silence = 0;
  private active = true;
  private delivering = false;
  private noiseFloor = 0.002;
  constructor(
    private onAudio: (blob: Blob) => Promise<void>,
    private onError: (message: string) => void,
    private onStopped: () => void = () => {},
  ) {}
  async start() {
    try {
      // Resume in the permission-button gesture, before the permission promise.
      this.context = new AudioContext();
      const resumed = this.context.resume();
      void resumed.catch(() => {});
      this.stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
        },
        video: false,
      });
      if (!this.active) {
        this.stream.getTracks().forEach((t) => t.stop());
        return;
      }
      let timer: ReturnType<typeof setTimeout> | undefined;
      try {
        await Promise.race([resumed, new Promise<void>((resolve) => {
          timer = setTimeout(resolve, 500);
        })]);
      } finally { clearTimeout(timer); }
      if (!this.active) return;
      if (this.context.state !== "running") throw new Error("Browser audio is suspended. Enable the microphone again.");
      this.source = this.context.createMediaStreamSource(this.stream);
      this.analyser = this.context.createAnalyser();
      this.analyser.fftSize = 256;
      this.source.connect(this.analyser);
      this.processor = this.context.createScriptProcessor(4096, 1, 1);
      this.sink = this.context.createGain();
      this.sink.gain.value = 0;
      this.source.connect(this.processor);
      this.processor.connect(this.sink);
      this.sink.connect(this.context.destination);
      this.processor.onaudioprocess = (e) => {
        if (!this.active || this.delivering) return;
        const data = new Float32Array(e.inputBuffer.getChannelData(0));
        let energy = 0;
        for (const x of data) energy += x * x;
        const rms = Math.sqrt(energy / data.length);
        // Track quiet input conservatively; do not let speech raise the noise floor.
        const threshold = Math.max(0.006, Math.min(0.018, this.noiseFloor * 3));
        if (rms < threshold) this.noiseFloor = this.noiseFloor * 0.98 + rms * 0.02;
        if (rms > threshold) {
          this.voiced = true;
          this.silence = 0;
        } else this.silence += data.length;
        this.chunks.push(data);
        this.count += data.length;
        const rate = this.context!.sampleRate;
        if (
          this.count >= rate * 10 ||
          (this.voiced && this.silence > rate * 0.85 && this.count > rate * 0.5)
        ) {
          void this.flush();
        } else if (!this.voiced && this.count > rate * 2) {
          this.chunks = [];
          this.count = 0;
        }
      };
      this.stream.getAudioTracks().forEach(
        (t) =>
          (t.onended = () => {
            if (this.active) {
              this.stop();
              this.onError(
                "Microphone disconnected. Use the keyboard or enable the microphone again.",
              );
            }
          }),
      );
    } catch (e) {
      this.stop();
      throw e;
    }
  }
  async flush() {
    if (this.delivering) return;
    const chunks = this.chunks,
      count = this.count,
      voiced = this.voiced,
      rate = this.context?.sampleRate;
    this.chunks = [];
    this.count = 0;
    this.voiced = false;
    this.silence = 0;
    if (!voiced || !rate) return;
    const samples = new Float32Array(count);
    let offset = 0;
    for (const chunk of chunks) {
      samples.set(chunk, offset);
      offset += chunk.length;
    }
    this.delivering = true;
    try {
      await this.onAudio(encodeWav(samples, rate));
    } catch (e) {
      this.onError(
        e instanceof Error ? e.message : "Speech recognition failed.",
      );
    } finally {
      this.delivering = false;
    }
  }
  reset() {
    this.chunks = [];
    this.count = 0;
    this.voiced = false;
    this.silence = 0;
  }
  stop() {
    this.active = false;
    this.onStopped();
    if (this.processor) {
      this.processor.onaudioprocess = null;
      this.processor.disconnect();
    }
    this.source?.disconnect();
    this.analyser?.disconnect();
    this.sink?.disconnect();
    this.stream?.getTracks().forEach((t) => {
      t.onended = null;
      t.stop();
    });
    void this.context?.close();
    this.reset();
  }
}
