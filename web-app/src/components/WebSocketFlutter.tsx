import { useEffect, useRef, useState } from "react";
import { initializeApp, getApps, getApp } from "firebase/app";
import { getDatabase, ref, onValue, off, DataSnapshot } from "firebase/database";
import { getWebSocketBotInfo, resetWebSocketBot, type WebSocketBotInfo } from "../api/backendClient";

export type Message = { role: "user" | "bot"; text: string; ts: number };

function getFirebaseApp() {
  return getApps().length
    ? getApp()
    : initializeApp({ databaseURL: import.meta.env.VITE_FIREBASE_DATABASE_URL });
}

// ---------------------------------------------------------------------------
// Transcript panel — rendered in the right sidebar by App.tsx
// ---------------------------------------------------------------------------

export function WebSocketTranscriptPanel({ messages }: { messages: Message[] }) {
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
            Click "Connect Transcript" then speak in the Flutter app…
          </p>
        ) : (
          messages.map((msg, i) => (
            <div key={i} className="flex flex-col gap-0.5 text-sm px-3 py-2 rounded-lg">
              <span className={`font-semibold text-xs uppercase tracking-wide ${
                msg.role === "user" ? "text-gray-500" : "text-violet-400"
              }`}>
                {msg.role === "user" ? "You" : "Bot"}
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

export default function WebSocketFlutter({
  onMessages,
}: {
  onMessages: (msgs: Message[]) => void;
}) {
  const [info, setInfo] = useState<WebSocketBotInfo | null>(null);
  const [fetchError, setFetchError] = useState<string | null>(null);
  const [resetting, setResetting] = useState(false);

  // Fetch bot info on mount
  useEffect(() => {
    getWebSocketBotInfo()
      .then(setInfo)
      .catch((e) => setFetchError(e instanceof Error ? e.message : String(e)));
  }, []);

  const handleNewSession = async () => {
    setResetting(true);
    onMessages([]);
    try {
      const newInfo = await resetWebSocketBot();
      setInfo(newInfo);
    } catch (e) {
      setFetchError(e instanceof Error ? e.message : String(e));
    } finally {
      setResetting(false);
    }
  };

  // Auto-subscribe to Firebase transcript as soon as we have a session_id
  useEffect(() => {
    if (!info) return;

    const app = getFirebaseApp();
    const database = getDatabase(app);
    const messagesRef = ref(database, `sessions/${info.session_id}/messages`);

    const handleSnapshot = (snapshot: DataSnapshot) => {
      const data = snapshot.val();
      if (!data) { onMessages([]); return; }
      const parsed: Message[] = Object.values(data) as Message[];
      parsed.sort((a, b) => a.ts - b.ts);
      onMessages(parsed);
    };

    onValue(messagesRef, handleSnapshot);
    return () => {
      off(messagesRef, "value", handleSnapshot);
      onMessages([]);
    };
  }, [info]);

  return (
    <div className="max-w-4xl mx-auto px-6 py-10">
      <h2 className="text-2xl font-semibold text-gray-100 mb-1">
        Example 05 — WebSocket Transport
      </h2>
      <p className="text-sm text-gray-500 mb-8">
        One always-on WebSocket bot — no Daily.co. The Flutter app fetches the same URL and
        connects automatically. Transcript appears in the panel on the left in real time.
      </p>

      {fetchError && (
        <p className="text-red-400 text-sm">Error fetching bot info: {fetchError}</p>
      )}

      {!info && !fetchError && (
        <p className="text-gray-500 text-sm">Loading bot info…</p>
      )}

      {info && (
        <div className="space-y-5">
          <div className="bg-gray-800 border border-gray-700 rounded-xl p-5 space-y-3">
            <div className="flex items-center gap-2">
              <span className="w-2 h-2 rounded-full bg-green-500 shrink-0" />
              <span className="text-sm text-gray-300 font-medium">Bot is running</span>
            </div>
            <div className="space-y-2">
              <div className="flex items-start gap-3">
                <span className="text-xs text-gray-500 w-24 shrink-0 pt-0.5">WebSocket URL</span>
                <code className="text-sm text-violet-300 font-mono break-all">{info.ws_url}</code>
              </div>
              <div className="flex items-start gap-3">
                <span className="text-xs text-gray-500 w-24 shrink-0 pt-0.5">Session ID</span>
                <code className="text-sm text-gray-400 font-mono break-all">{info.session_id}</code>
              </div>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <button
              onClick={handleNewSession}
              disabled={resetting}
              className="px-4 py-2 bg-gray-700 hover:bg-gray-600 disabled:opacity-50 text-gray-200 text-sm font-medium rounded-lg transition-colors cursor-pointer"
            >
              {resetting ? "Resetting…" : "New Session"}
            </button>
            <span className="text-xs text-gray-600">
              Clears the current session and starts a fresh one
            </span>
          </div>

          <div className="bg-gray-900 border border-gray-700 rounded-xl p-5">
            <p className="text-sm font-medium text-gray-300 mb-1">Open the Flutter app</p>
            <p className="text-sm text-gray-400">
              The app fetches this same WebSocket URL from the backend and connects automatically.
              Speak into the phone — the transcript appears in the panel on the left.
            </p>
          </div>
        </div>
      )}
    </div>
  );
}
