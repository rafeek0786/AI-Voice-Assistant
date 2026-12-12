export interface Message {
  id: string;
  role: "user" | "assistant";
  text: string;
  source?: string;
  intent?: string;
  at?: string;
}
export interface Pending {
  id: string;
  label: string;
  expires_at: number | string;
  kind: string;
}
export interface State {
  csrf_token: string;
  messages: Message[];
  system: {
    available?: boolean;
    source?: string;
    observed_at?: string;
    cpu_percent?: number;
    memory_percent?: number;
    memory_available_gb?: number;
    battery_percent?: number | null;
    battery_plugged?: boolean;
    platform?: string;
  };
  capabilities: {
    apps?: Record<string, boolean>;
    llm?: Record<string, unknown>;
    [key: string]: unknown;
  };
  voice: Record<string, unknown>;
  pending_actions: Pending[];
  timers?: {
    id: string;
    label: string;
    remaining_seconds: number;
    done: boolean;
  }[];
  reply?: { text: string; intent: string };
}
let token = "";
let bootstrap: Promise<State> | undefined;
async function read<T>(response: Response): Promise<T> {
  if (!response.ok) {
    let detail = "";
    try {
      const body = await response.json();
      detail = typeof body.detail === "string" ? body.detail : body.error || "";
    } catch {
      /* response may not be JSON */
    }
    throw new Error(detail || `Local service returned ${response.status}.`);
  }
  return response.json();
}
export function getState() {
  if (!bootstrap)
    bootstrap = fetch("/api/state", { credentials: "same-origin" })
      .then(read<State>)
      .then((s) => {
        token = s.csrf_token;
        return s;
      })
      .finally(() => {
        bootstrap = undefined;
      });
  return bootstrap;
}
export async function post<T>(path: string, body: unknown): Promise<T> {
  if (!token) await getState();
  return read<T>(
    await fetch(path, {
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json", "X-CSRF-Token": token },
      body: JSON.stringify(body),
    }),
  );
}
export type RecognitionMode = "wake" | "command" | "interrupt" | "confirmation";
export async function transcribe(blob: Blob, mode: RecognitionMode = "command") {
  if (!token) await getState();
  return read<{ text: string }>(
    await fetch("/api/transcribe", {
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "audio/wav", "X-CSRF-Token": token, "X-Recognition-Mode": mode },
      body: blob,
    }),
  );
}
export async function speech(text: string, voice: string, speed: number) {
  if (!token) await getState();
  const response = await fetch("/api/speech", {
    method: "POST",
    credentials: "same-origin",
    headers: { "Content-Type": "application/json", "X-CSRF-Token": token },
    body: JSON.stringify({ text, voice, speed }),
  });
  if (!response.ok) {
    await read(response);
  }
  return response.blob();
}
