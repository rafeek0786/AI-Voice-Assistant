import { act, cleanup, render, screen, fireEvent, waitFor, within } from "@testing-library/react";
import { afterEach, it, expect, vi } from "vitest";
import App from "./App";
import { getState, post, speech, transcribe } from "./api";
import { Playback } from "./playback";
import { Microphone } from "./audio";
afterEach(() => { cleanup(); vi.restoreAllMocks(); vi.clearAllMocks(); });
vi.mock("./Core", () => ({ default: () => null }));
vi.mock("./api", () => ({
  getState: vi.fn(async () => ({
    csrf_token: "test",
    messages: [],
    system: { available: false },
    capabilities: { apps: {} },
    voice: { voices: { bm_george: "George" } },
    pending_actions: [],
    timers: [],
  })),
  post: vi.fn(),
  speech: vi.fn(),
  transcribe: vi.fn(),
}));
it("names the actual speed and volume sliders independently from their readouts", async () => {
  render(<App />);
  fireEvent.click(
    screen.getByRole("button", { name: "Voice and privacy settings" }),
  );
  const speed = await screen.findByRole("slider", { name: /Speaking speed/ });
  const volume = screen.getByRole("slider", { name: /Playback volume/ });
  expect(speed).toHaveAttribute("min", "0.75");
  expect(speed).toHaveAttribute("max", "1.3");
  expect(volume).toHaveAttribute("max", "1");
  fireEvent.keyDown(document, { key: "Escape" });
  await waitFor(() =>
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument(),
  );
  expect(
    screen.getByRole("button", { name: "Voice and privacy settings" }),
  ).toHaveFocus();
});

it("arms response audio in the form gesture before a delayed answer and reports voice generation", async () => {
  const order: string[] = [];
  vi.spyOn(Playback.prototype, "arm").mockImplementation(() => { order.push("arm"); });
  vi.spyOn(Playback.prototype, "load").mockResolvedValue();
  const state = await getState();
  vi.mocked(post).mockImplementation(async () => { order.push("request"); return { ...state, reply: {text: "Ready", intent: "answer"} }; });
  let finish!: (blob: Blob) => void;
  vi.mocked(speech).mockImplementation(() => new Promise((resolve) => { finish = resolve; }));
  render(<App />);
  const input = screen.getByRole("textbox");
  fireEvent.change(input, { target: {value: "hello"} });
  fireEvent.submit(input.closest("form")!);
  expect(order.slice(0, 2)).toEqual(["arm", "request"]);
  expect(await screen.findByText("Generating voice…")).toBeInTheDocument();
  expect(screen.queryByText("Listening to you")).not.toBeInTheDocument();
  finish(new Blob(["voice"]));
  await waitFor(() => expect(Playback.prototype.load).toHaveBeenCalled());
});

it("uses interrupt recognition during an in-flight typed answer and ignores background commands", async () => {
  vi.spyOn(Playback.prototype, "arm").mockImplementation(() => {});
  vi.spyOn(Microphone.prototype, "stop").mockImplementation(() => {});
  let capture!: (blob: Blob) => Promise<void>;
  vi.spyOn(Microphone.prototype, "start").mockImplementation(async function (this: Microphone) {
    capture = (this as unknown as {onAudio: (blob: Blob) => Promise<void>}).onAudio;
  });
  vi.mocked(transcribe).mockResolvedValue({text: "open calculator"});
  const state = await getState();
  let answer!: (value: typeof state) => void;
  vi.mocked(post).mockImplementation(() => new Promise((resolve) => { answer = resolve; }));
  render(<App />);
  fireEvent.click(screen.getByRole("button", {name: "Enable microphone"}));
  fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", {name: "Enable microphone"}));
  await waitFor(() => expect(screen.getByRole("button", {name: "Disable microphone"})).toBeInTheDocument());
  const input = screen.getByRole("textbox");
  fireEvent.change(input, {target: {value: "explain gravity"}});
  fireEvent.submit(input.closest("form")!);
  await act(async () => { await capture(new Blob(["capture"])); });
  expect(transcribe).toHaveBeenCalledWith(expect.any(Blob), "interrupt");
  expect(post).toHaveBeenCalledTimes(1);
  await act(async () => { answer(state); });
  await waitFor(() => expect(screen.queryByText("Processing locally…")).not.toBeInTheDocument());
});
