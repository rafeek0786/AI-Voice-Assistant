import { afterEach, describe, expect, it, vi } from "vitest";
import { Playback } from "./playback";

class Context {
  static instances: Context[] = [];
  state: AudioContextState = "suspended";
  destination = {};
  onstatechange: (() => void) | null = null;
  resume = vi.fn(async () => { this.state = "running"; });
  close = vi.fn(async () => { this.state = "closed"; });
  decodeAudioData = vi.fn(async () => ({}));
  sources: { buffer: null; connect: ReturnType<typeof vi.fn>; disconnect: ReturnType<typeof vi.fn>; start: ReturnType<typeof vi.fn>; stop: ReturnType<typeof vi.fn>; onended: (() => void) | null }[] = [];
  constructor() { Context.instances.push(this); }
  createBufferSource() {
    const source = { buffer: null, connect: vi.fn(), disconnect: vi.fn(), start: vi.fn(), stop: vi.fn(), onended: null as (() => void) | null };
    this.sources.push(source); return source;
  }
  createGain() { return { gain: { value: 0 }, connect: vi.fn(), disconnect: vi.fn() }; }
  createAnalyser() { return { fftSize: 0, connect: vi.fn(), disconnect: vi.fn() }; }
}
const blob = { arrayBuffer: async () => new ArrayBuffer(8) } as Blob;
function fixture() {
  vi.stubGlobal("AudioContext", Context); Context.instances = [];
  const events = { started: vi.fn(), stopped: vi.fn(), blocked: vi.fn(), ended: vi.fn() };
  return { player: new Playback(events), events };
}
afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals(); });
describe("gesture-unlocked response playback", () => {
  it("resumes synchronously in the gesture, then plays delayed speech through a real source and meter", async () => {
    const {player, events} = fixture();
    player.arm();
    const context = Context.instances[0];
    expect(context.resume).toHaveBeenCalledTimes(1);
    expect(events.started).not.toHaveBeenCalled();
    await player.load(blob);
    expect(context.sources[0].start).toHaveBeenCalledTimes(1);
    expect(events.started).toHaveBeenCalledWith(expect.objectContaining({ fftSize: 256 }));
    player.stop();
    expect(context.sources[0].stop).toHaveBeenCalled();
    expect(context.close).not.toHaveBeenCalled();
    player.arm(); await player.load(blob);
    expect(Context.instances).toHaveLength(1);
    player.dispose(); expect(context.close).toHaveBeenCalledTimes(1);
  });
  it("offers retry when resume never settles, without pretending to speak", async () => {
    vi.useFakeTimers();
    const {player, events} = fixture(); player.arm();
    const context = Context.instances[0]; context.state = "suspended";
    context.resume.mockImplementation(() => new Promise<void>(() => {}));
    const loading = player.load(blob);
    await vi.advanceTimersByTimeAsync(450); await loading;
    expect(events.blocked).toHaveBeenCalledTimes(1);
    expect(events.started).not.toHaveBeenCalled();
    context.resume.mockImplementation(async () => { context.state = "running"; });
    player.arm(); await player.play();
    expect(events.started).toHaveBeenCalledTimes(1);
    await player.play(); expect(context.sources).toHaveLength(1);
    player.dispose();
  });
  it("discards decoding that finishes after Stop", async () => {
    const {player, events} = fixture(); player.arm();
    let decoded!: (value: object) => void;
    Context.instances[0].decodeAudioData.mockImplementation(() => new Promise((resolve) => { decoded = resolve; }));
    const loading = player.load(blob);
    await Promise.resolve();
    player.stop(); decoded({}); await loading;
    expect(events.started).not.toHaveBeenCalled();
    expect(Context.instances[0].sources).toHaveLength(0);
    player.dispose();
  });
  it("clears Speaking and retains a retry when the device suspends playback", async () => {
    const {player, events} = fixture(); player.arm(); await player.load(blob);
    const context = Context.instances[0]; context.state = "suspended"; context.onstatechange?.();
    expect(player.playing).toBe(false); expect(events.blocked).toHaveBeenCalled();
    expect(context.sources[0].disconnect).toHaveBeenCalled(); player.dispose();
  });
});
