import ObserversUI from "./components/ObserversUI";
import { TranscriptPanel } from "./components/ObserversUI";
import { useState } from "react";
import type { Message } from "./components/ObserversUI";

export default function App() {
  const [messages, setMessages] = useState<Message[]>([]);
  return (
    <div className="flex min-h-screen bg-[#16171d] text-gray-100">
      <TranscriptPanel messages={messages} />
      <main className="flex-1 overflow-auto">
        <ObserversUI onMessages={setMessages} />
      </main>
    </div>
  );
}
