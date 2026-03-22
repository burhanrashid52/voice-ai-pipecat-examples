import { useState } from "react";
import DailyRoom from "./components/DailyRoom";
import CalendarBot from "./components/CalendarBot";
import ObserversUI, { TranscriptPanel, type Message } from "./components/ObserversUI";
import ModelSwitching from "./components/ModelSwitching";
import WebSocketFlutter, { WebSocketTranscriptPanel } from "./components/WebSocketFlutter";
import RecallMeeting, { RecallTranscriptPanel } from "./components/RecallMeeting";
import TavusAvatar from "./components/TavusAvatar";
import TavusAvatarWebRTC from "./components/TavusAvatarWebRTC";

const EXAMPLES = [
  { id: "01", label: "01 — Basic Daily.co Bot" },
  { id: "02", label: "02 — Tool Chain: Google Calendar" },
  { id: "03", label: "03 — Observers: Live Transcript" },
  { id: "04", label: "04 — Model Switching" },
  { id: "05", label: "05 — WebSocket Transport" },
  { id: "06", label: "06 — Recall.ai: Meeting Bot" },
  { id: "07", label: "07 — Avatar: Tavus (iframe)" },
  { id: "08", label: "08 — Avatar: Tavus (WebRTC)" },
];

function App() {
  const [activeExample, setActiveExample] = useState("01");
  const [transcriptMessages, setTranscriptMessages] = useState<Message[]>([]);

  return (
    <div className="flex min-h-screen bg-[#16171d] text-gray-100">
      {/* Sidebar */}
      <aside className="w-64 shrink-0 border-r border-gray-800 py-8 px-4">
        <p className="text-xs font-semibold uppercase tracking-widest text-gray-500 mb-4 px-2">
          Examples
        </p>
        <nav className="space-y-1">
          {EXAMPLES.map((ex) => (
            <button
              key={ex.id}
              onClick={() => setActiveExample(ex.id)}
              className={`w-full text-left px-3 py-2 rounded-lg text-sm transition-colors cursor-pointer ${
                activeExample === ex.id
                  ? "bg-violet-700 text-white font-medium"
                  : "text-gray-400 hover:bg-gray-800 hover:text-gray-200"
              }`}
            >
              {ex.label}
            </button>
          ))}
        </nav>
      </aside>

      {/* Transcript panel — visible for Examples 03, 05, and 06, placed between sidebar and main */}
      {activeExample === "03" && (
        <TranscriptPanel messages={transcriptMessages} />
      )}
      {activeExample === "05" && (
        <WebSocketTranscriptPanel messages={transcriptMessages} />
      )}
      {activeExample === "06" && (
        <RecallTranscriptPanel messages={transcriptMessages} />
      )}

      {/* Main content */}
      <main className="flex-1 overflow-auto">
        {activeExample === "01" && <DailyRoom />}
        {activeExample === "02" && <CalendarBot />}
        {activeExample === "03" && (
          <ObserversUI onMessages={setTranscriptMessages} />
        )}
        {activeExample === "04" && <ModelSwitching />}
        {activeExample === "05" && (
          <WebSocketFlutter onMessages={setTranscriptMessages} />
        )}
        {activeExample === "06" && (
          <RecallMeeting onMessages={setTranscriptMessages} />
        )}
        {activeExample === "07" && <TavusAvatar />}
        {activeExample === "08" && <TavusAvatarWebRTC />}
      </main>
    </div>
  );
}

export default App;
