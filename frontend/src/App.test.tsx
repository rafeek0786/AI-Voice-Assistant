import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { it, expect, vi } from "vitest";
import App from "./App";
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
