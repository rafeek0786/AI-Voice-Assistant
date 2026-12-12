import { describe, it, expect } from "vitest";
import { classifySpeech, encodeWav } from "./audio";
describe("local speech routing", () => {
  it("gates sleeping commands behind a wake phrase", () => {
    expect(classifySpeech("open calculator", "wake", false).type).toBe(
      "ignore",
    );
    expect(
      classifySpeech("Hey Jarvis, open calculator", "wake", false),
    ).toEqual({ type: "message", text: "open calculator" });
  });
  it("ignores empty recognition and preserves a bare wake for acknowledgment", () => {
    expect(classifySpeech("", "conversation", false).type).toBe("ignore");
    expect(classifySpeech("Hey Jarvis.", "wake", false)).toEqual({type: "message", text: ""});
  });
  it("permits follow-ups and strips a wake phrase", () => {
    expect(classifySpeech("explain that", "conversation", false)).toEqual({
      type: "message",
      text: "explain that",
    });
  });
  it("accepts only exact stop phrases during playback", () => {
    expect(
      classifySpeech("Hey Jarvis open calculator", "conversation", true).type,
    ).toBe("ignore");
    expect(classifySpeech("Stop Jarvis.", "wake", true).type).toBe("stop");
    expect(
      classifySpeech(
        "Please stop Jarvis then open calculator",
        "conversation",
        true,
      ).type,
    ).toBe("ignore");
  });
  it("ties an exact confirmation to the captured pending action", () => {
    expect(classifySpeech("confirm", "wake", false, "abc")).toEqual({
      type: "confirm",
      id: "abc",
    });
    expect(
      classifySpeech("I confirm restart", "conversation", false, "abc").type,
    ).toBe("message");
    expect(classifySpeech("confirm", "wake", false).type).toBe("ignore");
    expect(classifySpeech("cancel", "conversation", false, "abc")).toEqual({
      type: "cancel",
      id: "abc",
    });
  });
  it("distinguishes wake-only sleep from actual microphone disable", () => {
    expect(classifySpeech("go to sleep", "conversation", false).type).toBe(
      "sleep",
    );
    expect(classifySpeech("stop listening", "wake", false).type).toBe(
      "disable",
    );
  });
});
describe("PCM encoder", () => {
  it("writes correct mono 16-bit WAV lengths and sample rate", async () => {
    const blob = encodeWav(new Float32Array([0, -1, 1, 0.5]), 16000);
    expect(blob.type).toBe("audio/wav");
    expect(blob.size).toBe(52);
    const buffer = await new Promise<ArrayBuffer>((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result as ArrayBuffer);
      reader.onerror = reject;
      reader.readAsArrayBuffer(blob);
    });
    const view = new DataView(buffer);
    expect(view.getUint32(24, true)).toBe(16000);
    expect(view.getUint16(22, true)).toBe(1);
    expect(view.getInt16(46, true)).toBe(-32768);
    expect(view.getInt16(48, true)).toBe(32767);
  });
});
