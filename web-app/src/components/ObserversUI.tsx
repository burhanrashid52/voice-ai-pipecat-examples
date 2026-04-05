import { useEffect, useRef, useState } from "react";
import { initializeApp, getApps, getApp } from "firebase/app";
import { getDatabase, ref, onValue, off, DataSnapshot } from "firebase/database";
import {
  startTranscriptBot,
  stopTranscriptBot,
  type ObserverBotSession,
} from "../api/backendClient";

// ---------------------------------------------------------------------------
// Firebase initialisation — only the databaseURL is needed for Realtime DB.
// ---------------------------------------------------------------------------

function getFirebaseApp() {
  return getApps().length
    ? getApp()
    : initializeApp({ databaseURL: import.meta.env.VITE_FIREBASE_DATABASE_URL });
}

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------

export interface Message {
  role: "user" | "assistant" | "tool";
  text: string;
  ts: number;
}

type Status = "idle" | "loading" | "active" | "error";

// ---------------------------------------------------------------------------
// Transcript panel — rendered in the right sidebar by App.tsx
// ---------------------------------------------------------------------------

export function TranscriptPanel({ messages }: { messages: Message[] }) {
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  return (
    <aside className="w-96 shrink-0 border-r border-gray-800 py-8 px-4 flex flex-col">
      <p className="text-xs font-semibold uppercase tracking-widest text-gray-500 mb-4 px-2">
        Live Transcript
      </p>
      <div className="flex-1 overflow-y-auto space-y-3">
        {messages.length === 0 ? (
          <p className="text-sm text-gray-600 italic px-2">
            Start speaking — transcript will appear here…
          </p>
        ) : (
          messages.map((msg, i) => (
            <div
              key={i}
              className={`flex flex-col gap-0.5 text-sm px-3 py-2 rounded-lg ${
                msg.role === "tool" ? "bg-gray-800 border border-gray-700" : ""
              }`}
            >
              <span
                className={`font-semibold text-xs uppercase tracking-wide ${
                  msg.role === "user"
                    ? "text-gray-500"
                    : msg.role === "tool"
                    ? "text-amber-400"
                    : "text-violet-400"
                }`}
              >
                {msg.role === "user" ? "You" : msg.role === "tool" ? "Tool Call" : "Bot"}
              </span>
              <span className={msg.role === "tool" ? "text-gray-400 font-mono text-xs break-all" : "text-gray-200"}>
                {msg.text}
              </span>
            </div>
          ))
        )}
        <div ref={bottomRef} />
      </div>
    </aside>
  );
}

// ---------------------------------------------------------------------------
// Main component
// ---------------------------------------------------------------------------

export default function ObserversUI({
  onMessages,
}: {
  onMessages: (msgs: Message[]) => void;
}) {
  const [status, setStatus] = useState<Status>("idle");
  const [session, setSession] = useState<ObserverBotSession | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Subscribe to Firebase when a session is active
  useEffect(() => {
    if (!session) return;

    const app = getFirebaseApp();
    const database = getDatabase(app);
    const messagesRef = ref(database, `sessions/${session.session_id}/messages`);

    const handleSnapshot = (snapshot: DataSnapshot) => {
      const data = snapshot.val();
      if (!data) {
        onMessages([]);
        return;
      }
      const parsed: Message[] = Object.values(data) as Message[];
      parsed.sort((a, b) => a.ts - b.ts);
      onMessages(parsed);
    };

    onValue(messagesRef, handleSnapshot);

    return () => {
      off(messagesRef, "value", handleSnapshot);
    };
  }, [session]);

  const handleStart = async () => {
    setStatus("loading");
    onMessages([]);
    try {
      const s = await startTranscriptBot();
      setSession(s);
      setStatus("active");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Unknown error");
      setStatus("error");
    }
  };

  const handleStop = async () => {
    if (session) await stopTranscriptBot(session.room_url);
    setSession(null);
    setStatus("idle");
    onMessages([]);
  };

  return (
    <div className="max-w-4xl mx-auto px-6 py-10">
      <h2 className="text-2xl font-semibold text-gray-100 mb-1">
        Example 03 — Observers: Live Transcript via Firebase
      </h2>
      <p className="text-sm text-gray-500 mb-8">
        Pipeline observers push every user utterance and bot reply to Firebase
        Realtime DB — the transcript panel updates in real time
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
            className="w-full h-[500px] rounded-xl border border-gray-700"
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
