import { useEffect, useRef, useState } from "react";
import { initializeApp, getApps, getApp } from "firebase/app";
import { getDatabase, ref, onValue, off, DataSnapshot } from "firebase/database";
import { startPhoneCall, stopPhoneCall, type PhoneCallSession } from "../api/backendClient";
import { type Message } from "./ObserversUI";

function getFirebaseApp() {
  return getApps().length
    ? getApp()
    : initializeApp({ databaseURL: import.meta.env.VITE_FIREBASE_DATABASE_URL });
}

type Status = "idle" | "calling" | "active" | "error";

// ---------------------------------------------------------------------------
// Transcript panel — rendered in the right sidebar by App.tsx
// ---------------------------------------------------------------------------

export function PhoneTranscriptPanel({ messages }: { messages: Message[] }) {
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
            Start a call — transcript will appear here…
          </p>
        ) : (
          messages.map((msg, i) => (
            <div key={i} className="flex flex-col gap-0.5 text-sm px-3 py-2 rounded-lg">
              <span
                className={`font-semibold text-xs uppercase tracking-wide ${
                  msg.role === "user" ? "text-gray-500" : "text-violet-400"
                }`}
              >
                {msg.role === "user" ? "Caller" : "Bot"}
              </span>
              <span className="text-gray-200">{msg.text}</span>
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

export default function PhoneBot({
  onMessages,
}: {
  onMessages: (msgs: Message[]) => void;
}) {
  const [status, setStatus] = useState<Status>("idle");
  const [phoneNumber, setPhoneNumber] = useState("");
  const [session, setSession] = useState<PhoneCallSession | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Subscribe to Firebase transcript when a session is active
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
    return () => off(messagesRef, "value", handleSnapshot);
  }, [session]);

  const handleCall = async () => {
    if (!phoneNumber.trim()) return;
    setStatus("calling");
    setError(null);
    onMessages([]);
    try {
      const s = await startPhoneCall(phoneNumber.trim());
      setSession(s);
      setStatus("active");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Unknown error");
      setStatus("error");
    }
  };

  const handleStop = async () => {
    if (session) await stopPhoneCall(session.session_id);
    setSession(null);
    setStatus("idle");
    onMessages([]);
  };

  return (
    <div className="max-w-4xl mx-auto px-6 py-10">
      <h2 className="text-2xl font-semibold text-gray-100 mb-1">
        Example 04 — Twilio Phone Call
      </h2>
      <p className="text-sm text-gray-500 mb-8">
        Enter a phone number and the bot will call you. Talk to the bot over a regular phone call —
        no app, no browser. The live transcript appears in the panel on the right.
      </p>

      {(status === "idle" || status === "error") && (
        <div className="space-y-4">
          <div>
            <label className="block text-sm text-gray-400 mb-1">
              Phone number (E.164 format, e.g. <span className="font-mono text-gray-300">+15551234567</span>)
            </label>
            <input
              type="tel"
              value={phoneNumber}
              onChange={(e) => setPhoneNumber(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && handleCall()}
              placeholder="+15551234567"
              className="w-full max-w-xs px-4 py-2.5 rounded-lg bg-gray-800 border border-gray-700 text-gray-100 placeholder-gray-600 focus:outline-none focus:border-violet-500 font-mono"
            />
          </div>
          {status === "error" && (
            <p className="text-red-400 text-sm">Error: {error}</p>
          )}
          <button
            onClick={handleCall}
            disabled={!phoneNumber.trim()}
            className="px-6 py-2.5 bg-violet-600 hover:bg-violet-500 disabled:opacity-40 disabled:cursor-not-allowed text-white font-semibold rounded-lg transition-colors cursor-pointer"
          >
            Call
          </button>
        </div>
      )}

      {status === "calling" && (
        <div className="space-y-2">
          <p className="text-gray-400">Placing call to <span className="font-mono text-gray-200">{phoneNumber}</span>…</p>
          <p className="text-xs text-gray-600">Twilio will call your phone. Pick up to start talking to the bot.</p>
        </div>
      )}

      {status === "active" && session && (
        <div className="space-y-6">
          <div className="flex items-center gap-3">
            <span className="inline-block w-2.5 h-2.5 rounded-full bg-green-400 animate-pulse" />
            <span className="text-gray-300 text-sm">
              Call active — <span className="font-mono text-gray-400">{phoneNumber}</span>
            </span>
          </div>

          <div className="text-xs text-gray-600 font-mono space-y-0.5">
            <p>session: {session.session_id}</p>
            <p>call sid: {session.call_sid}</p>
          </div>

          <button
            onClick={handleStop}
            className="px-6 py-2.5 bg-red-700 hover:bg-red-600 text-white font-semibold rounded-lg transition-colors cursor-pointer"
          >
            Hang Up
          </button>
        </div>
      )}
    </div>
  );
}
