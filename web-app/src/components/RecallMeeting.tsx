import { useEffect, useRef, useState } from "react";
import { initializeApp, getApps, getApp } from "firebase/app";
import { getDatabase, ref, onValue, off, DataSnapshot } from "firebase/database";
import {
  startMeetingBot,
  getMeetingBotStatus,
  stopMeetingBot,
  type RecallBotStarted,
} from "../api/backendClient";
import { type Message } from "./ObserversUI";

export { type Message };

function getFirebaseApp() {
  return getApps().length
    ? getApp()
    : initializeApp({ databaseURL: import.meta.env.VITE_FIREBASE_DATABASE_URL });
}

// ---------------------------------------------------------------------------
// Transcript panel — rendered in the sidebar by App.tsx
// ---------------------------------------------------------------------------

export function RecallTranscriptPanel({ messages }: { messages: Message[] }) {
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  return (
    <aside className="w-96 shrink-0 border-r border-gray-800 py-8 px-4 flex flex-col">
      <p className="text-xs font-semibold uppercase tracking-widest text-gray-500 mb-4 px-2">
        Meeting Transcript
      </p>
      <div className="flex-1 overflow-y-auto space-y-3">
        {messages.length === 0 ? (
          <p className="text-sm text-gray-600 italic px-2">
            Bot transcript will appear here once it joins the meeting…
          </p>
        ) : (
          messages.map((msg, i) => (
            <div key={i} className="flex flex-col gap-0.5 text-sm px-3 py-2 rounded-lg">
              <span
                className={`font-semibold text-xs uppercase tracking-wide ${
                  msg.role === "user" ? "text-gray-500" : "text-violet-400"
                }`}
              >
                {msg.role === "user" ? "Meeting" : "Bot"}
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

type Status = "idle" | "starting" | "joining" | "active" | "error";

export default function RecallMeeting({
  onMessages,
}: {
  onMessages: (msgs: Message[]) => void;
}) {
  const [status, setStatus] = useState<Status>("idle");
  const [meetingUrl, setMeetingUrl] = useState("");
  const [botSession, setBotSession] = useState<RecallBotStarted | null>(null);
  const [botStatus, setBotStatus] = useState<string>("");
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  // Subscribe to Firebase transcript whenever we have a session_id
  useEffect(() => {
    if (!sessionId) return;

    const app = getFirebaseApp();
    const database = getDatabase(app);
    const messagesRef = ref(database, `sessions/${sessionId}/messages`);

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
  }, [sessionId]);

  // Poll Recall status until bot is in the meeting
  const startPolling = (recallBotId: string, knownSessionId: string) => {
    pollRef.current = setInterval(async () => {
      try {
        const result = await getMeetingBotStatus(recallBotId);
        setBotStatus(result.status);
        if (result.in_call) {
          clearInterval(pollRef.current!);
          pollRef.current = null;
          setSessionId(knownSessionId);
          setStatus("active");
        }
      } catch (e) {
        clearInterval(pollRef.current!);
        pollRef.current = null;
        setError(e instanceof Error ? e.message : "Polling error");
        setStatus("error");
      }
    }, 3000);
  };

  const handleStart = async () => {
    if (!meetingUrl.trim()) return;
    setStatus("starting");
    setError(null);
    onMessages([]);
    try {
      const session = await startMeetingBot(meetingUrl.trim());
      setBotSession(session);
      setStatus("joining");
      setBotStatus("joining");
      startPolling(session.recall_bot_id, session.session_id);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Unknown error");
      setStatus("error");
    }
  };

  const handleStop = async () => {
    if (pollRef.current) {
      clearInterval(pollRef.current);
      pollRef.current = null;
    }
    if (botSession) {
      await stopMeetingBot(botSession.recall_bot_id).catch(() => {});
    }
    setBotSession(null);
    setSessionId(null);
    setBotStatus("");
    setStatus("idle");
    onMessages([]);
  };

  return (
    <div className="max-w-4xl mx-auto px-6 py-10">
      <h2 className="text-2xl font-semibold text-gray-100 mb-1">
        Example 06 — Recall.ai: Meeting Bot
      </h2>
      <p className="text-sm text-gray-500 mb-8">
        Send a Pipecat bot into any Zoom, Google Meet, or Microsoft Teams call via Recall.ai.
        The bot listens to the meeting audio, responds via Pipecat's pipeline, and the transcript
        appears in real time.
      </p>

      {status === "idle" && (
        <div className="space-y-4 max-w-xl">
          <div>
            <label className="block text-sm text-gray-400 mb-1.5" htmlFor="meeting-url">
              Meeting URL
            </label>
            <input
              id="meeting-url"
              type="url"
              value={meetingUrl}
              onChange={(e) => setMeetingUrl(e.target.value)}
              placeholder="https://zoom.us/j/… or https://meet.google.com/…"
              className="w-full px-3 py-2 bg-gray-800 border border-gray-700 rounded-lg text-sm text-gray-100 placeholder-gray-600 focus:outline-none focus:border-violet-500"
            />
          </div>
          <button
            onClick={handleStart}
            disabled={!meetingUrl.trim()}
            className="px-6 py-2.5 bg-violet-600 hover:bg-violet-500 disabled:opacity-40 disabled:cursor-not-allowed text-white font-semibold rounded-lg transition-colors cursor-pointer"
          >
            Send Bot to Meeting
          </button>
        </div>
      )}

      {status === "starting" && (
        <p className="text-gray-500 text-sm">Creating Recall.ai bot…</p>
      )}

      {status === "joining" && (
        <div className="space-y-3">
          <div className="flex items-center gap-3">
            <span className="w-2 h-2 rounded-full bg-yellow-400 animate-pulse shrink-0" />
            <span className="text-sm text-gray-300">
              Bot is joining the meeting
              {botStatus ? <span className="text-gray-500 ml-2">({botStatus})</span> : null}
            </span>
          </div>
          <p className="text-xs text-gray-600">Polling Recall.ai every 3 seconds…</p>
          <button
            onClick={handleStop}
            className="px-4 py-2 bg-gray-700 hover:bg-gray-600 text-gray-300 text-sm rounded-lg transition-colors cursor-pointer"
          >
            Cancel
          </button>
        </div>
      )}

      {status === "active" && botSession && (
        <div className="space-y-4">
          <div className="bg-gray-800 border border-gray-700 rounded-xl p-5 space-y-3">
            <div className="flex items-center gap-2">
              <span className="w-2 h-2 rounded-full bg-green-500 shrink-0" />
              <span className="text-sm text-gray-300 font-medium">Bot is in the meeting</span>
            </div>
            <div className="space-y-1.5">
              <div className="flex items-start gap-3">
                <span className="text-xs text-gray-500 w-28 shrink-0 pt-0.5">Recall Bot ID</span>
                <code className="text-xs text-gray-400 font-mono break-all">{botSession.recall_bot_id}</code>
              </div>
              <div className="flex items-start gap-3">
                <span className="text-xs text-gray-500 w-28 shrink-0 pt-0.5">Session ID</span>
                <code className="text-xs text-gray-400 font-mono break-all">{sessionId}</code>
              </div>
            </div>
          </div>

          <button
            onClick={handleStop}
            className="px-6 py-2.5 bg-red-700 hover:bg-red-600 text-white font-semibold rounded-lg transition-colors cursor-pointer"
          >
            Remove Bot from Meeting
          </button>
        </div>
      )}

      {status === "error" && (
        <div className="space-y-3">
          <p className="text-red-400 text-sm">Error: {error}</p>
          <button
            onClick={() => { setStatus("idle"); setError(null); }}
            className="px-6 py-2.5 bg-violet-600 hover:bg-violet-500 text-white font-semibold rounded-lg transition-colors cursor-pointer"
          >
            Try Again
          </button>
        </div>
      )}
    </div>
  );
}
