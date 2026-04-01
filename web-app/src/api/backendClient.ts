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

export async function startDailyBot(): Promise<BotSession> {
  const res = await fetch(`${BASE}/api/daily-bot/start`, { method: "POST" });
  if (!res.ok) {
    throw new Error(`Failed to start bot: ${await res.text()}`);
  }
  return res.json();
}

export async function stopDailyBot(room_url: string): Promise<void> {
  await fetch(`${BASE}/api/daily-bot/stop?room_url=${encodeURIComponent(room_url)}`, {
    method: "POST",
  });
}

// ---------------------------------------------------------------------------
// Example 02 — Tool Chain (Google Calendar)
// ---------------------------------------------------------------------------

export async function startCalendarBot(): Promise<BotSession> {
  const res = await fetch(`${BASE}/api/calendar-bot/start`, { method: "POST" });
  if (!res.ok) {
    throw new Error(`Failed to start bot: ${await res.text()}`);
  }
  return res.json();
}

export async function stopCalendarBot(room_url: string): Promise<void> {
  await fetch(`${BASE}/api/calendar-bot/stop?room_url=${encodeURIComponent(room_url)}`, {
    method: "POST",
  });
}

// ---------------------------------------------------------------------------
// Example 03 — Observers + Firebase Realtime
// ---------------------------------------------------------------------------

export async function startTranscriptBot(): Promise<ObserverBotSession> {
  const res = await fetch(`${BASE}/api/transcript-bot/start`, { method: "POST" });
  if (!res.ok) {
    throw new Error(`Failed to start bot: ${await res.text()}`);
  }
  return res.json();
}

export async function stopTranscriptBot(room_url: string): Promise<void> {
  await fetch(`${BASE}/api/transcript-bot/stop?room_url=${encodeURIComponent(room_url)}`, {
    method: "POST",
  });
}

// ---------------------------------------------------------------------------
// Example 05 — Twilio Phone Call
// ---------------------------------------------------------------------------

export interface PhoneCallSession {
  session_id: string;
  call_sid: string;
}

export async function startPhoneCall(to: string): Promise<PhoneCallSession> {
  const res = await fetch(
    `${BASE}/api/phone-bot/call?to=${encodeURIComponent(to)}`,
    { method: "POST" }
  );
  if (!res.ok) {
    throw new Error(`Failed to start call: ${await res.text()}`);
  }
  return res.json();
}

export async function stopPhoneCall(session_id: string): Promise<void> {
  await fetch(`${BASE}/api/phone-bot/stop?session_id=${encodeURIComponent(session_id)}`, {
    method: "POST",
  });
}

// ---------------------------------------------------------------------------
// Example 04 (old) — Model Switching (kept for reference, not used in nav)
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

export async function startModelSwitchingBot(model: SupportedModel): Promise<ModelBotSession> {
  const res = await fetch(
    `${BASE}/api/model-switching/start?model=${encodeURIComponent(model)}`,
    { method: "POST" }
  );
  if (!res.ok) {
    throw new Error(`Failed to start bot: ${await res.text()}`);
  }
  return res.json();
}

export async function stopModelSwitchingBot(room_url: string): Promise<void> {
  await fetch(`${BASE}/api/model-switching/stop?room_url=${encodeURIComponent(room_url)}`, {
    method: "POST",
  });
}

// ---------------------------------------------------------------------------
// Example 04 — WebSocket Transport (always-on)
// ---------------------------------------------------------------------------

export interface WebSocketBotInfo {
  ws_url: string;
  session_id: string;
}

export async function getWebSocketBotInfo(): Promise<WebSocketBotInfo> {
  const res = await fetch(`${BASE}/api/websocket-bot/info`);
  if (!res.ok) {
    throw new Error(`Failed to fetch bot info: ${await res.text()}`);
  }
  return res.json();
}

export async function resetWebSocketBot(): Promise<WebSocketBotInfo> {
  const res = await fetch(`${BASE}/api/websocket-bot/reset`, { method: "POST" });
  if (!res.ok) {
    throw new Error(`Failed to reset bot: ${await res.text()}`);
  }
  return res.json();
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

export async function startMeetingBot(meetingUrl: string, botName?: string): Promise<RecallBotStarted> {
  const params = new URLSearchParams({ meeting_url: meetingUrl });
  if (botName) params.set("recall_bot_name", botName);
  const res = await fetch(`${BASE}/api/meeting-bot/start?${params}`, { method: "POST" });
  if (!res.ok) {
    throw new Error(`Failed to start Recall bot: ${await res.text()}`);
  }
  return res.json();
}

export async function getMeetingBotStatus(recallBotId: string): Promise<RecallBotStatus> {
  const res = await fetch(`${BASE}/api/meeting-bot/status/${encodeURIComponent(recallBotId)}`);
  if (!res.ok) {
    throw new Error(`Failed to get Recall bot status: ${await res.text()}`);
  }
  return res.json();
}

export async function stopMeetingBot(recallBotId: string): Promise<void> {
  await fetch(
    `${BASE}/api/meeting-bot/stop?recall_bot_id=${encodeURIComponent(recallBotId)}`,
    { method: "POST" }
  );
}

// ---------------------------------------------------------------------------
// Example 07 — Human Avatar with Tavus CVI (iframe)
// ---------------------------------------------------------------------------

export interface TavusSession {
  conversation_id: string;
  conversation_url: string;
}

export async function startAvatarIframe(): Promise<TavusSession> {
  const res = await fetch(`${BASE}/api/avatar-iframe/start`, { method: "POST" });
  if (!res.ok) {
    throw new Error(`Failed to start Tavus bot: ${await res.text()}`);
  }
  return res.json();
}

export async function stopAvatarIframe(conversation_id: string): Promise<void> {
  await fetch(`${BASE}/api/avatar-iframe/stop?conversation_id=${encodeURIComponent(conversation_id)}`, {
    method: "POST",
  });
}

// ---------------------------------------------------------------------------
// Example 08 — Human Avatar: Tavus CVI — Custom WebRTC (daily-js)
// ---------------------------------------------------------------------------

export async function startAvatarWebRTC(): Promise<TavusSession> {
  const res = await fetch(`${BASE}/api/avatar-webrtc/start`, { method: "POST" });
  if (!res.ok) {
    throw new Error(`Failed to start Tavus WebRTC bot: ${await res.text()}`);
  }
  return res.json();
}

export async function stopAvatarWebRTC(conversation_id: string): Promise<void> {
  await fetch(`${BASE}/api/avatar-webrtc/stop?conversation_id=${encodeURIComponent(conversation_id)}`, {
    method: "POST",
  });
}
