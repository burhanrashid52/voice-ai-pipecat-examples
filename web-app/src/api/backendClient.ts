const BASE = import.meta.env.VITE_BACKEND_URL ?? "http://localhost:7860";

export interface BotSession {
  room_url: string;
  token: string;
}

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
