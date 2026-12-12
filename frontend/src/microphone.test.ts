import { afterEach, expect, it, vi } from "vitest";
import { Microphone } from "./audio";
afterEach(() => vi.unstubAllGlobals());
it("releases the capture graph and reports a microphone track ending", async () => {
  const track = { stop: vi.fn(), onended: null as (() => void) | null };
  const node = () => ({ connect: vi.fn(), disconnect: vi.fn() });
  const context = { state: "running", sampleRate: 48000, destination: {}, resume: vi.fn(async () => {}), close: vi.fn(async () => {}), createMediaStreamSource: node, createAnalyser: () => ({...node(), fftSize: 256}), createScriptProcessor: () => ({...node(), onaudioprocess: null}), createGain: () => ({...node(), gain: { value: 0 }}) };
  vi.stubGlobal("AudioContext", class { constructor() { return context; } });
  vi.stubGlobal("navigator", { mediaDevices: { getUserMedia: vi.fn(async () => ({ getTracks: () => [track], getAudioTracks: () => [track] })) } });
  const stopped = vi.fn(), error = vi.fn();
  const mic = new Microphone(vi.fn(), error, stopped);
  const starting = mic.start();
  expect(context.resume).toHaveBeenCalledTimes(1);
  await starting; track.onended?.();
  expect(stopped).toHaveBeenCalledTimes(1); expect(error).toHaveBeenCalledWith(expect.stringContaining("disconnected"));
  expect(track.stop).toHaveBeenCalledTimes(1); expect(context.close).toHaveBeenCalledTimes(1);
});
