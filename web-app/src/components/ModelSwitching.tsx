import { useState } from "react";
import {
  startModelSwitchingBot,
  stopModelSwitchingBot,
  MODEL_OPTIONS,
  type ModelBotSession,
  type SupportedModel,
} from "../api/backendClient";

type Status = "idle" | "loading" | "active" | "error";

export default function ModelSwitching() {
  const [status, setStatus] = useState<Status>("idle");
  const [session, setSession] = useState<ModelBotSession | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [selectedModel, setSelectedModel] = useState<SupportedModel>("gpt-4o");

  const handleStart = async () => {
    setStatus("loading");
    setError(null);
    try {
      const s = await startModelSwitchingBot(selectedModel);
      setSession(s);
      setStatus("active");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Unknown error");
      setStatus("error");
    }
  };

  const handleStop = async () => {
    if (session) await stopModelSwitchingBot(session.room_url);
    setSession(null);
    setStatus("idle");
  };

  return (
    <div className="max-w-4xl mx-auto px-6 py-10">
      <h2 className="text-2xl font-semibold text-gray-100 mb-1">
        Example 04 — Model Switching
      </h2>
      <p className="text-sm text-gray-500 mb-8">
        Select an LLM from the dropdown and start a voice bot — same pipeline, different brain
      </p>

      {(status === "idle" || status === "error") && (
        <div className="space-y-4">
          <div>
            <label
              htmlFor="model-select"
              className="block text-sm font-medium text-gray-400 mb-2"
            >
              LLM Model
            </label>
            <select
              id="model-select"
              value={selectedModel}
              onChange={(e) => setSelectedModel(e.target.value as SupportedModel)}
              className="w-72 bg-gray-800 border border-gray-700 text-gray-100 text-sm rounded-lg px-3 py-2.5 focus:outline-none focus:ring-2 focus:ring-violet-500 cursor-pointer"
            >
              {MODEL_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
          </div>

          {status === "error" && (
            <p className="text-red-400 text-sm">Error: {error}</p>
          )}

          <button
            onClick={handleStart}
            className="px-6 py-2.5 bg-violet-600 hover:bg-violet-500 text-white font-semibold rounded-lg transition-colors cursor-pointer"
          >
            Start Bot
          </button>
        </div>
      )}

      {status === "loading" && (
        <p className="text-gray-500">Starting bot with {selectedModel}...</p>
      )}

      {status === "active" && session && (
        <div className="space-y-4">
          <div className="inline-flex items-center gap-2 text-sm bg-gray-800 border border-gray-700 rounded-lg px-3 py-1.5">
            <span className="w-2 h-2 rounded-full bg-green-500 shrink-0" />
            <span className="text-gray-300">
              Running{" "}
              <span className="font-medium text-gray-100">{session.model}</span>
            </span>
          </div>
          <iframe
            src={`${session.room_url}?t=${session.token}`}
            allow="microphone; camera; display-capture"
            title="Daily.co voice call"
            className="w-full h-[600px] rounded-xl border border-gray-700"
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
