/**
 * Example 08 — Tavus CVI: Custom WebRTC via @daily-co/daily-js
 *
 * Tavus is built on Daily.co — the conversation_url is a `tavus.daily.co/…`
 * room. There is no raw WebRTC (SDP/ICE) API exposed by Tavus, so we use
 * the @daily-co/daily-js SDK (a thin wrapper around RTCPeerConnection) to
 * join the room programmatically instead of through an <iframe>.
 *
 * What this shows vs Example 07:
 *   Ex 07  — <iframe src={conversation_url}> : Tavus controls the UI
 *   Ex 08  — daily-js createCallObject()     : we control the UI
 *
 * With daily-js we subscribe to the avatar's video track and render it in a
 * plain <video> element — no Tavus chrome, no iframe sandbox restrictions.
 */

import { useEffect, useRef, useState } from "react";
import Daily from "@daily-co/daily-js";
import type { DailyCall, DailyParticipant } from "@daily-co/daily-js";
import { startAvatarWebRTC, stopAvatarWebRTC, type TavusSession } from "../api/backendClient";

type Status = "idle" | "loading" | "joining" | "active" | "error";

export default function TavusAvatarWebRTC() {
  const [status, setStatus] = useState<Status>("idle");
  const [session, setSession] = useState<TavusSession | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [connectionInfo, setConnectionInfo] = useState<string | null>(null);

  const videoRef = useRef<HTMLVideoElement>(null);
  const callRef = useRef<DailyCall | null>(null);

  const handleStart = async () => {
    setStatus("loading");
    setError(null);
    setConnectionInfo(null);

    let s: TavusSession;
    try {
      s = await startAvatarWebRTC();
      setSession(s);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Unknown error");
      setStatus("error");
      return;
    }

    setStatus("joining");
    setConnectionInfo("Creating Daily.co peer connection…");

    // Create a headless Daily call object — no iframe, no Daily UI
    const call = Daily.createCallObject({
      audioSource: true,   // capture local mic
      videoSource: false,  // we don't send local video
    });
    callRef.current = call;

    // ── WebRTC lifecycle events ──────────────────────────────────────────
    call.on("joining-meeting", () => {
      setConnectionInfo("Joining Daily.co room — exchanging SDP offer/answer…");
    });

    call.on("joined-meeting", () => {
      setConnectionInfo("Joined — waiting for avatar participant…");
      setStatus("active");
    });

    call.on("participant-joined", (event) => {
      const p = event?.participant as DailyParticipant | undefined;
      if (!p || p.local) return;
      setConnectionInfo(`Avatar participant joined (id: ${p.session_id.slice(0, 8)}…)`);
    });

    call.on("track-started", (event) => {
      const p = event?.participant as DailyParticipant | undefined;
      const track = event?.track as MediaStreamTrack | undefined;
      if (!p || p.local || track?.kind !== "video") return;
      setConnectionInfo("Avatar video track active — rendering stream");
      if (videoRef.current) {
        videoRef.current.srcObject = new MediaStream([track]);
      }
    });

    call.on("track-stopped", (event) => {
      const p = event?.participant as DailyParticipant | undefined;
      const track = event?.track as MediaStreamTrack | undefined;
      if (!p || p.local || track?.kind !== "video") return;
      if (videoRef.current?.srcObject) {
        videoRef.current.srcObject = null;
      }
    });

    call.on("participant-left", () => {
      if (videoRef.current?.srcObject) {
        videoRef.current.srcObject = null;
      }
      setConnectionInfo("Avatar participant left the room");
    });

    call.on("error", (err) => {
      const msg = (err as { errorMsg?: string })?.errorMsg ?? "Daily.co call error";
      setError(msg);
      setStatus("error");
    });

    // ── Join the Tavus Daily.co room ─────────────────────────────────────
    // conversation_url is a public tavus.daily.co/… URL joinable without a token
    try {
      await call.join({ url: s.conversation_url });
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to join Daily room");
      setStatus("error");
      call.destroy();
      callRef.current = null;
    }
  };

  const handleStop = async () => {
    if (callRef.current) {
      await callRef.current.leave();
      callRef.current.destroy();
      callRef.current = null;
    }
    if (session) await stopAvatarWebRTC(session.conversation_id);
    setSession(null);
    setStatus("idle");
    setConnectionInfo(null);
    if (videoRef.current) videoRef.current.srcObject = null;
  };

  // Clean up on unmount
  useEffect(() => {
    return () => {
      if (callRef.current) {
        callRef.current.leave().then(() => callRef.current?.destroy());
        callRef.current = null;
      }
    };
  }, []);

  return (
    <div className="max-w-4xl mx-auto px-6 py-10">
      <h2 className="text-2xl font-semibold text-gray-100 mb-1">
        Example 08 — Human Avatar: Tavus CVI (Custom WebRTC)
      </h2>
      <p className="text-sm text-gray-500 mb-6">
        Same Tavus avatar as Example 07, but instead of an{" "}
        <code className="text-violet-400">&lt;iframe&gt;</code> we use{" "}
        <code className="text-violet-400">@daily-co/daily-js</code> to join the underlying
        Daily.co room programmatically. We subscribe to the avatar's video track and render it
        in a plain <code className="text-violet-400">&lt;video&gt;</code> element — full UI
        control, no Tavus chrome.
      </p>

      <div className="bg-gray-800/50 rounded-xl p-4 text-sm text-gray-400 space-y-2 mb-8">
        <p className="font-semibold text-gray-300">Why daily-js is required</p>
        <p>
          Tavus doesn't expose raw SDP/ICE endpoints — it delegates all WebRTC signaling to
          Daily.co's managed infrastructure. The{" "}
          <code className="text-violet-400">conversation_url</code> is a{" "}
          <code className="text-violet-400">tavus.daily.co/…</code> room; joining it
          programmatically requires the Daily.co SDK.{" "}
          <code className="text-violet-400">daily-js</code> wraps{" "}
          <code className="text-violet-400">RTCPeerConnection</code> and exposes the WebRTC
          lifecycle (SDP exchange, ICE, track subscription) as JavaScript events.
        </p>
      </div>

      {status === "idle" && (
        <button
          onClick={handleStart}
          className="px-6 py-2.5 bg-violet-600 hover:bg-violet-500 text-white font-semibold rounded-lg transition-colors cursor-pointer"
        >
          Start Avatar
        </button>
      )}

      {(status === "loading" || status === "joining") && (
        <p className="text-gray-500">
          {status === "loading" ? "Creating Tavus conversation…" : "Joining Daily.co room…"}
        </p>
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

      {(status === "active" || status === "joining") && (
        <div className="space-y-4">
          {connectionInfo && (
            <div className="flex items-center gap-2 text-xs text-gray-500 font-mono bg-gray-900 rounded-lg px-3 py-2">
              <span className="w-2 h-2 rounded-full bg-violet-500 animate-pulse shrink-0" />
              {connectionInfo}
            </div>
          )}

          {session && (
            <div className="text-xs text-gray-600 font-mono truncate">
              Daily room:{" "}
              <span className="text-gray-400">{session.conversation_url}</span>
            </div>
          )}

          <div className="relative bg-gray-900 rounded-xl overflow-hidden aspect-video max-w-2xl">
            <video
              ref={videoRef}
              autoPlay
              playsInline
              className="w-full h-full object-cover"
            />
            <div className="absolute inset-0 flex items-center justify-center pointer-events-none">
              <p className="text-gray-600 text-sm">Waiting for avatar video track…</p>
            </div>
          </div>

          <button
            onClick={handleStop}
            className="px-6 py-2.5 bg-red-700 hover:bg-red-600 text-white font-semibold rounded-lg transition-colors cursor-pointer"
          >
            Stop Avatar
          </button>
        </div>
      )}
    </div>
  );
}
