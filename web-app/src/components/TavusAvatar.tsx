import { useState } from "react";
import { startAvatarIframe, stopAvatarIframe, type TavusSession } from "../api/backendClient";

type Status = "idle" | "loading" | "active" | "error";

export default function TavusAvatar() {
  const [status, setStatus] = useState<Status>("idle");
  const [session, setSession] = useState<TavusSession | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleStart = async () => {
    setStatus("loading");
    setError(null);
    try {
      const s = await startAvatarIframe();
      setSession(s);
      setStatus("active");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Unknown error");
      setStatus("error");
    }
  };

  const handleStop = async () => {
    if (session) await stopAvatarIframe(session.conversation_id);
    setSession(null);
    setStatus("idle");
  };

  return (
    <div className="max-w-4xl mx-auto px-6 py-10">
      <h2 className="text-2xl font-semibold text-gray-100 mb-1">
        Example 07 — Human Avatar: Tavus CVI
      </h2>
      <p className="text-sm text-gray-500 mb-8">
        A talking video avatar powered by Tavus CVI. The backend uses{" "}
        <code className="text-violet-400">TavusTransport</code> — no Daily room needed. Tavus
        creates the conversation room internally; we embed the{" "}
        <code className="text-violet-400">conversation_url</code> in an iframe.
      </p>

      {status === "idle" && (
        <button
          onClick={handleStart}
          className="px-6 py-2.5 bg-violet-600 hover:bg-violet-500 text-white font-semibold rounded-lg transition-colors cursor-pointer"
        >
          Start Avatar
        </button>
      )}

      {status === "loading" && (
        <p className="text-gray-500">Starting avatar — this may take a few seconds…</p>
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
            src={session.conversation_url}
            allow="microphone; camera; display-capture"
            title="Tavus avatar conversation"
            className="w-full h-[600px] rounded-xl border border-gray-700"
          />
          <button
            onClick={handleStop}
            className="px-6 py-2.5 bg-red-700 hover:bg-red-600 text-white font-semibold rounded-lg transition-colors cursor-pointer"
          >
            Stop Avatar
          </button>
        </div>
      )}
    </div>
  );
}
