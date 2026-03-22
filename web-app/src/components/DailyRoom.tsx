import { useState } from "react";
import { startDailyBot, stopDailyBot, type BotSession } from "../api/backendClient";

type Status = "idle" | "loading" | "active" | "error";

export default function DailyRoom() {
  const [status, setStatus] = useState<Status>("idle");
  const [session, setSession] = useState<BotSession | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleStart = async () => {
    setStatus("loading");
    setError(null);
    try {
      const s = await startDailyBot();
      setSession(s);
      setStatus("active");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Unknown error");
      setStatus("error");
    }
  };

  const handleStop = async () => {
    if (session) await stopDailyBot(session.room_url);
    setSession(null);
    setStatus("idle");
  };

  return (
    <div className="max-w-4xl mx-auto px-6 py-10">
      <h2 className="text-2xl font-semibold text-gray-100 mb-1">
        Example 01 — Basic Daily.co Bot
      </h2>
      <p className="text-sm text-gray-500 mb-8">
        A minimal voice bot: Daily transport + OpenAI Whisper STT + GPT-4o + Cartesia TTS
      </p>

      {status === "idle" && (
        <button
          onClick={handleStart}
          className="px-6 py-2.5 bg-violet-600 hover:bg-violet-500 text-white font-semibold rounded-lg transition-colors cursor-pointer"
        >
          Start Bot
        </button>
      )}

      {status === "loading" && (
        <p className="text-gray-500">Starting bot...</p>
      )}

      {status === "error" && (
        <div className="space-y-3">
          <p className="text-red-400">Error: {error}</p>
          <button
            onClick={handleStart}
            className="px-6 py-2.5 bg-violet-600 hover:bg-violet-500 text-white font-semibold rounded-lg transition-colors cursor-pointer"
          >
            Retry
          </button>
        </div>
      )}

      {status === "active" && session && (
        <div className="space-y-4">
          <iframe
            src={`${session.room_url}?t=${session.token}`}
            allow="microphone; camera; display-capture"
            title="Daily.co voice call"
            className="w-full h-[600px] rounded-xl border border-gray-700"
          />
          <button
            onClick={handleStop}
            className="px-6 py-2.5 bg-red-700 hover:bg-red-600 text-white font-semibold rounded-lg transition-colors cursor-pointer"
          >
            Stop Bot
          </button>
        </div>
      )}
    </div>
  );
}
