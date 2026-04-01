import { BrowserRouter, NavLink, Navigate, Route, Routes } from "react-router-dom";
import DailyRoom from "./components/DailyRoom";
import CalendarBot from "./components/CalendarBot";
import ObserversUI, { TranscriptPanel, type Message } from "./components/ObserversUI";
import PhoneBot, { PhoneTranscriptPanel } from "./components/PhoneBot";
import WebSocketFlutter, { WebSocketTranscriptPanel } from "./components/WebSocketFlutter";
import RecallMeeting, { RecallTranscriptPanel } from "./components/RecallMeeting";
import TavusAvatar from "./components/TavusAvatar";
import TavusAvatarWebRTC from "./components/TavusAvatarWebRTC";
import { useState } from "react";

const EXAMPLES = [
  { path: "/daily-bot", label: "01 — Basic Daily.co Bot" },
  { path: "/calendar-bot", label: "02 — Tool Chain: Google Calendar" },
  { path: "/transcript-bot", label: "03 — Observers: Live Transcript" },
  { path: "/websocket-bot", label: "04 — WebSocket Transport" },
  { path: "/phone-bot", label: "05 — Twilio Phone Call" },
  { path: "/meeting-bot", label: "06 — Recall.ai: Meeting Bot" },
  { path: "/avatar-iframe", label: "07 — Avatar: Tavus (iframe)" },
  { path: "/avatar-webrtc", label: "08 — Avatar: Tavus (WebRTC)" },
];

function Layout() {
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
            <NavLink
              key={ex.path}
              to={ex.path}
              className={({ isActive }) =>
                `block px-3 py-2 rounded-lg text-sm transition-colors ${
                  isActive
                    ? "bg-violet-700 text-white font-medium"
                    : "text-gray-400 hover:bg-gray-800 hover:text-gray-200"
                }`
              }
            >
              {ex.label}
            </NavLink>
          ))}
        </nav>
      </aside>

      {/* Transcript panels — visible on their respective routes */}
      <Routes>
        <Route
          path="/transcript-bot"
          element={<TranscriptPanel messages={transcriptMessages} />}
        />
        <Route
          path="/phone-bot"
          element={<PhoneTranscriptPanel messages={transcriptMessages} />}
        />
        <Route
          path="/websocket-bot"
          element={<WebSocketTranscriptPanel messages={transcriptMessages} />}
        />
        <Route
          path="/meeting-bot"
          element={<RecallTranscriptPanel messages={transcriptMessages} />}
        />
        <Route path="*" element={null} />
      </Routes>

      {/* Main content */}
      <main className="flex-1 overflow-auto">
        <Routes>
          <Route path="/" element={<Navigate to="/daily-bot" replace />} />
          <Route path="/daily-bot" element={<DailyRoom />} />
          <Route path="/calendar-bot" element={<CalendarBot />} />
          <Route
            path="/transcript-bot"
            element={<ObserversUI onMessages={setTranscriptMessages} />}
          />
          <Route
            path="/phone-bot"
            element={<PhoneBot onMessages={setTranscriptMessages} />}
          />
          <Route
            path="/websocket-bot"
            element={<WebSocketFlutter onMessages={setTranscriptMessages} />}
          />
          <Route
            path="/meeting-bot"
            element={<RecallMeeting onMessages={setTranscriptMessages} />}
          />
          <Route path="/avatar-iframe" element={<TavusAvatar />} />
          <Route path="/avatar-webrtc" element={<TavusAvatarWebRTC />} />
        </Routes>
      </main>
    </div>
  );
}

function App() {
  return (
    <BrowserRouter>
      <Layout />
    </BrowserRouter>
  );
}

export default App;
