import WebSocketFlutter, { WebSocketTranscriptPanel } from "./components/WebSocketFlutter";
import { useState } from "react";
import type { Message } from "./components/WebSocketFlutter";

export default function App() {
  const [messages, setMessages] = useState<Message[]>([]);
  return (
    <div className="flex min-h-screen bg-[#16171d] text-gray-100">
      <WebSocketTranscriptPanel messages={messages} />
      <main className="flex-1 overflow-auto">
        <WebSocketFlutter onMessages={setMessages} />
      </main>
    </div>
  );
}
