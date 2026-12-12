import { afterEach, describe, expect, it, vi } from "vitest";
afterEach(() => {
  vi.unstubAllGlobals();
  vi.resetModules();
});
describe("same-origin local service", () => {
  it("shares concurrent bootstrap requests and attaches the session CSRF token", async () => {
    const response = {
      csrf_token: "session-token",
      messages: [],
      pending_actions: [],
    };
    const fetcher = vi
      .fn()
      .mockResolvedValue({ ok: true, json: async () => response });
    vi.stubGlobal("fetch", fetcher);
    const api = await import("./api");
    const [a, b] = await Promise.all([api.getState(), api.getState()]);
    expect(a).toBe(b);
    expect(fetcher).toHaveBeenCalledTimes(1);
    await api.post("/api/action/confirm", { id: "pending-123" });
    expect(fetcher).toHaveBeenLastCalledWith(
      "/api/action/confirm",
      expect.objectContaining({
        credentials: "same-origin",
        method: "POST",
        headers: expect.objectContaining({ "X-CSRF-Token": "session-token" }),
        body: '{"id":"pending-123"}',
      }),
    );
  });
  it("surfaces service detail instead of inventing successful actions", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: false,
        status: 503,
        json: async () => ({
          detail: "Offline recognizer is not installed.",
        }),
      }),
    );
    const api = await import("./api");
    await expect(api.getState()).rejects.toThrow(
      "Offline recognizer is not installed.",
    );
  });
  it("sends the actual recognition mode with raw WAV data", async () => {
    const fetcher = vi.fn().mockResolvedValue({ ok: true, json: async () => ({ csrf_token: "token", text: "stop jarvis" }) });
    vi.stubGlobal("fetch", fetcher);
    const api = await import("./api");
    const wav = new Blob(["wav"], { type: "audio/wav" });
    await api.transcribe(wav, "interrupt");
    expect(fetcher).toHaveBeenLastCalledWith("/api/transcribe", expect.objectContaining({
      body: wav,
      headers: expect.objectContaining({ "X-Recognition-Mode": "interrupt", "Content-Type": "audio/wav" }),
    }));
  });

});
