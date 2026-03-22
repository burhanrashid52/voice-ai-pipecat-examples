const BASE = import.meta.env.VITE_BACKEND_URL ?? "http://localhost:7860";

export interface BotSession {
  room_url: string;
  token: string;
}

export interface ObserverBotSession extends BotSession {
  session_id: string;
}

// ---------------------------------------------------------------------------
// Example 01 — Basic Daily.co Bot
// ---------------------------------------------------------------------------

export async function startBot(): Promise<BotSession> {
  const res = await fetch(`${BASE}/api/01/start`, { method: "POST" });
  if (!res.ok) {
    throw new Error(`Failed to start bot: ${await res.text()}`);
  }
  return res.json();
}

export async function stopBot(room_url: string): Promise<void> {
  await fetch(`${BASE}/api/01/stop?room_url=${encodeURIComponent(room_url)}`, {
    method: "POST",
  });
}

// ---------------------------------------------------------------------------
// Example 02 — Tool Chain (Google Calendar)
// ---------------------------------------------------------------------------

export async function startBot02(): Promise<BotSession> {
  const res = await fetch(`${BASE}/api/02/start`, { method: "POST" });
  if (!res.ok) {
    throw new Error(`Failed to start bot: ${await res.text()}`);
  }
  return res.json();
}

export async function stopBot02(room_url: string): Promise<void> {
  await fetch(`${BASE}/api/02/stop?room_url=${encodeURIComponent(room_url)}`, {
    method: "POST",
  });
}

// ---------------------------------------------------------------------------
// Example 03 — Observers + Firebase Realtime
// ---------------------------------------------------------------------------

export async function startBot03(): Promise<ObserverBotSession> {
  const res = await fetch(`${BASE}/api/03/start`, { method: "POST" });
  if (!res.ok) {
    throw new Error(`Failed to start bot: ${await res.text()}`);
  }
  return res.json();
}

export async function stopBot03(room_url: string): Promise<void> {
  await fetch(`${BASE}/api/03/stop?room_url=${encodeURIComponent(room_url)}`, {
    method: "POST",
  });
}

// ---------------------------------------------------------------------------
// Example 04 — Model Switching
// ---------------------------------------------------------------------------

export interface ModelBotSession extends BotSession {
  model: string;
}

export type SupportedModel =
  | "gpt-4o"
  | "gpt-4o-mini"
  | "gemini-2.0-flash"
  | "gemini-1.5-pro"
  | "claude-sonnet-4-6"
  | "claude-haiku-4-5-20251001";

export const MODEL_OPTIONS: { value: SupportedModel; label: string }[] = [
  { value: "gpt-4o", label: "OpenAI — GPT-4o" },
  { value: "gpt-4o-mini", label: "OpenAI — GPT-4o mini" },
  { value: "gemini-2.0-flash", label: "Google — Gemini 2.0 Flash" },
  { value: "gemini-1.5-pro", label: "Google — Gemini 1.5 Pro" },
  { value: "claude-sonnet-4-6", label: "Anthropic — Claude Sonnet 4.6" },
  { value: "claude-haiku-4-5-20251001", label: "Anthropic — Claude Haiku 4.5" },
];

export async function startBot04(model: SupportedModel): Promise<ModelBotSession> {
  const res = await fetch(
    `${BASE}/api/04/start?model=${encodeURIComponent(model)}`,
    { method: "POST" }
  );
  if (!res.ok) {
    throw new Error(`Failed to start bot: ${await res.text()}`);
  }
  return res.json();
}

export async function stopBot04(room_url: string): Promise<void> {
  await fetch(`${BASE}/api/04/stop?room_url=${encodeURIComponent(room_url)}`, {
    method: "POST",
  });
}

// ---------------------------------------------------------------------------
// Example 07 — Human Avatar with Tavus CVI
// ---------------------------------------------------------------------------

export interface TavusSession {
  conversation_id: string;
  conversation_url: string;
}

export async function startBot07(): Promise<TavusSession> {
  const res = await fetch(`${BASE}/api/07/start`, { method: "POST" });
  if (!res.ok) {
    throw new Error(`Failed to start Tavus bot: ${await res.text()}`);
  }
  return res.json();
}

export async function stopBot07(conversation_id: string): Promise<void> {
  await fetch(`${BASE}/api/07/stop?conversation_id=${encodeURIComponent(conversation_id)}`, {
    method: "POST",
  });
}

// ---------------------------------------------------------------------------
// Example 08 — Human Avatar: Tavus CVI — Custom WebRTC (daily-js)
// ---------------------------------------------------------------------------

export async function startBot08(): Promise<TavusSession> {
  const res = await fetch(`${BASE}/api/08/start`, { method: "POST" });
  if (!res.ok) {
    throw new Error(`Failed to start Tavus WebRTC bot: ${await res.text()}`);
  }
  return res.json();
}

export async function stopBot08(conversation_id: string): Promise<void> {
  await fetch(`${BASE}/api/08/stop?conversation_id=${encodeURIComponent(conversation_id)}`, {
    method: "POST",
  });
}

// ---------------------------------------------------------------------------
// Example 06 — Recall.ai Meeting Bot
// ---------------------------------------------------------------------------

export interface RecallBotStarted {
  recall_bot_id: string;
  session_id: string;
}

export interface RecallBotStatus {
  status: string;        // e.g. "joining", "in_call_not_recording", "in_call_recording", "done"
  session_id: string | null;
  in_call: boolean;
}

export async function startBot06(meetingUrl: string, botName?: string): Promise<RecallBotStarted> {
  const params = new URLSearchParams({ meeting_url: meetingUrl });
  if (botName) params.set("recall_bot_name", botName);
  const res = await fetch(`${BASE}/api/06/start?${params}`, { method: "POST" });
  if (!res.ok) {
    throw new Error(`Failed to start Recall bot: ${await res.text()}`);
  }
  return res.json();
}

export async function getBot06Status(recallBotId: string): Promise<RecallBotStatus> {
  const res = await fetch(`${BASE}/api/06/status/${encodeURIComponent(recallBotId)}`);
  if (!res.ok) {
    throw new Error(`Failed to get Recall bot status: ${await res.text()}`);
  }
  return res.json();
}

export async function stopBot06(recallBotId: string): Promise<void> {
  await fetch(
    `${BASE}/api/06/stop?recall_bot_id=${encodeURIComponent(recallBotId)}`,
    { method: "POST" }
  );
}

// ---------------------------------------------------------------------------
// Example 05 — WebSocket Transport (always-on)
// ---------------------------------------------------------------------------

export interface WebSocketBotInfo {
  ws_url: string;
  session_id: string;
}

export async function getBot05Info(): Promise<WebSocketBotInfo> {
  const res = await fetch(`${BASE}/api/05/info`);
  if (!res.ok) {
    throw new Error(`Failed to fetch bot info: ${await res.text()}`);
  }
  return res.json();
}

export async function resetBot05(): Promise<WebSocketBotInfo> {
  const res = await fetch(`${BASE}/api/05/reset`, { method: "POST" });
  if (!res.ok) {
    throw new Error(`Failed to reset bot: ${await res.text()}`);
  }
  return res.json();
}
