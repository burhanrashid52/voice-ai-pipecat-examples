import RecallMeeting, { RecallTranscriptPanel } from "./components/RecallMeeting";
import { useState } from "react";
import type { Message } from "./components/ObserversUI";

export default function App() {
  const [messages, setMessages] = useState<Message[]>([]);
  return (
    <div className="flex min-h-screen bg-[#16171d] text-gray-100">
      <RecallTranscriptPanel messages={messages} />
      <main className="flex-1 overflow-auto">
        <RecallMeeting onMessages={setMessages} />
      </main>
    </div>
  );
}
