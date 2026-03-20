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
