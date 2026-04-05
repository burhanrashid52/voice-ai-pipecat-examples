# Example 08 — Human Avatar: Tavus CVI (Custom WebRTC)

Same Pipecat pipeline as Example 07. The difference is entirely on the frontend: instead of embedding the `conversation_url` in an `<iframe>`, the browser uses **`@daily-co/daily-js`** to join the underlying Daily.co room programmatically. The avatar's video track is subscribed to and rendered in a plain `<video>` element — full UI control, no Tavus chrome, no iframe sandbox restrictions.

## Project Structure

```
pipecate-demo-examples/
├── backend/
│   ├── main.py                             # FastAPI app + Tavus routes + bot pipeline
│   ├── requirements.txt
│   └── api/
│       ├── tavus.py                        # Tavus REST helpers (create/end conversation)
│       └── google_calendar.py              # Google Calendar tool functions + tool list
├── web-app/
│   └── src/
│       ├── App.tsx
│       ├── api/backendClient.ts
│       └── components/TavusAvatarWebRTC.tsx  # daily-js + custom <video> render
└── .env.example
```

## Setup

### 1. Configure environment

```bash
cp .env.example .env
```

**Required keys:**

| Key | Where to get it |
|-----|-----------------|
| `OPENAI_API_KEY` | [OpenAI Platform](https://platform.openai.com/api-keys) |
| `CARTESIA_API_KEY` | [Cartesia Dashboard](https://play.cartesia.ai) → API Keys |
| `CARTESIA_VOICE_ID` | Cartesia Dashboard → Voices → pick a voice → copy ID |
| `TAVUS_API_KEY` | [Tavus Dashboard](https://platform.tavus.io) → API Keys |
| `TAVUS_REPLICA_ID` | Tavus Dashboard → Replicas → pick a replica → copy ID |
| `TAVUS_PERSONA_ID` | *(optional)* — defaults to `pipecat-stream` |
| `GOOGLE_CALENDAR_CREDENTIALS` | Google Cloud Console → Service Account JSON (single-line) |
| `GOOGLE_CALENDAR_ID` | `primary` or your shared calendar ID |

Identical to Example 07 — no additional env vars needed.

### 2. Backend

```bash
cd backend
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --port 7860 --reload
```

### 3. Web app

```bash
cd web-app
npm install
npm run dev
```

Open http://localhost:5173, click **Start Avatar**, and the avatar video will appear directly in the page (no Tavus iframe).

---

## How it works

1. Click **Start Avatar** — backend creates a Tavus conversation, returns `conversation_url`
2. Browser calls `daily-js` `createCallObject()` and joins the `tavus.daily.co/...` room programmatically
3. `daily-js` handles SDP exchange and ICE negotiation with Daily's infrastructure
4. When the avatar's video track starts, it is subscribed to and rendered in a `<video>` element
5. Talk to the avatar — same Pipecat pipeline as Example 07 (STT → LLM → TTS → Tavus lip-sync)
6. Click **Stop Avatar** to leave the room and end the session

---

## Walkthrough

### The big picture

```
┌───────────────────────────────────────────────────────────────────┐
│  Browser (React)                                                  │
│  TavusAvatarWebRTC.tsx  ──POST /api/avatar-webrtc/start──►        │
└───────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌───────────────────────────────────────────────────────────────────┐
│  FastAPI  (main.py)                                               │
│  1. create_conversation()  → conversation_id, conversation_url   │
│  2. asyncio.create_task(run_bot(conversation_url))               │
│  3. return { conversation_id, conversation_url }  ─────────────► │
└───────────────────────────────────────────────────────────────────┘
                │                              │
                │                              ▼
                │  Browser:  Daily.createCallObject()
                │            call.join({ url: conversation_url })
                │            SDP offer/answer + ICE via Daily.co infrastructure
                │            subscribe to avatar video track
                │            render track in <video> element
                │
                ▼  TavusTransport connects to same Tavus room (WebRTC)
┌───────────────────────────────────────────────────────────────────┐
│  Bot pipeline  (run_bot in main.py) — identical to Example 07    │
│                                                                   │
│  TavusTransport.input() → VAD → STT → LLM (+tools) → TTS        │
│  TavusTransport.output() → Tavus avatar lip-syncs to TTS audio   │
└───────────────────────────────────────────────────────────────────┘
```

---

### Session lifecycle

```
Browser (daily-js)          FastAPI                 Tavus / Daily.co
      │                        │                          │
      │── POST /start ─────────►                          │
      │                        │── POST /v2/conversations ─►
      │                        │◄── { conv_id, conv_url } ─│
      │                        │  run_bot(conv_url)        │
      │                        │  TavusTransport joins room│
      │◄── { conv_id, conv_url }│                          │
      │                        │                          │
      │  Daily.createCallObject()                          │
      │  call.join({ url: conv_url })                      │
      │──── SDP offer ─────────────────────────────────────►
      │◄─── SDP answer ────────────────────────────────────│
      │──── ICE candidates ────────────────────────────────►
      │◄─── ICE candidates ────────────────────────────────│
      │                        │                          │
      │  "joined-meeting" event│                          │
      │  "participant-joined"  │  (avatar joins as participant)
      │  "track-started" (video)                          │
      │  videoRef.current.srcObject = new MediaStream([track])
      │                        │                          │
      │  [conversation — user mic → Daily → bot pipeline → avatar lip-sync]
      │                        │                          │
      │  handleStop()          │                          │
      │  call.leave() + call.destroy()                    │
      │── POST /stop ──────────►                          │
      │                        │  task.cancel()           │
      │                        │── POST /conversations/{id}/end ──────────────►
      │◄── { stopped } ────────│                          │
```

---

### The Pipecat pipeline

Identical to Example 07. See that branch's walkthrough for the full frame-by-frame diagram.

```python
pipeline = Pipeline([
    transport.input(),              # TavusTransport — user audio from Tavus room
    stt,                            # OpenAI Whisper
    context_aggregator.user(),      # LLMContextAggregatorPair
    llm,                            # GPT-4o + CALENDAR_TOOLS
    tts,                            # Cartesia TTS
    transport.output(),             # TavusTransport — TTS audio → avatar lip-sync
    context_aggregator.assistant(),
])
```

The backend is **identical to Example 07** — same `run_bot`, same `TavusTransport`, same tools, same event handlers.

---

### Key components

#### Backend — `TavusTransport` (unchanged)

See Example 07 walkthrough. The bot joins the same `tavus.daily.co/...` room, processes audio through the same pipeline, and sends TTS back to the avatar.

---

#### Frontend — `@daily-co/daily-js`

```
Daily.createCallObject({ audioSource: true, videoSource: false })
      │
      ▼
call.join({ url: conversation_url })
      │
      │  SDP offer/answer + ICE via Daily.co
      ▼
"joining-meeting"   → update connection info label
"joined-meeting"    → setStatus("active"), wait for avatar participant
"participant-joined"→ avatar participant appears
"track-started" (video, remote)
      │
      ▼
videoRef.current.srcObject = new MediaStream([track])
      │
      ▼
<video> element renders avatar stream
```

```tsx
const call = Daily.createCallObject({
  audioSource: true,    // capture local mic for the conversation
  videoSource: false,   // bot doesn't need our video
});

call.on("track-started", (event) => {
  const p = event?.participant;
  const track = event?.track;
  if (!p || p.local || track?.kind !== "video") return;
  videoRef.current.srcObject = new MediaStream([track]);
});

await call.join({ url: session.conversation_url });
```

`daily-js` is required because Tavus doesn't expose raw WebRTC signaling — the `conversation_url` is a Daily.co room, and the only way to join it programmatically is via the Daily SDK. `daily-js` wraps `RTCPeerConnection` and exposes the lifecycle as events.

---

#### Why daily-js instead of an iframe

| | Example 07 (iframe) | Example 08 (daily-js) |
|---|---|---|
| Tavus UI chrome | Shown (controls, branding) | Hidden — full custom UI |
| Avatar video | Inside iframe sandbox | In a `<video>` tag — style it freely |
| Local mic capture | Handled by iframe | Captured by `daily-js` (browser permission) |
| Custom overlays | Can't overlay the iframe | Any HTML/CSS over the `<video>` |
| Complexity | Low — one `<iframe>` tag | Higher — WebRTC lifecycle events |

Use the iframe approach (Example 07) unless you need to control the UI around the avatar. Use custom WebRTC (Example 08) when you need to embed the avatar video inside a larger application with custom controls or overlays.

---

### Event handlers (backend — unchanged from Example 07)

```python
@transport.event_handler("on_client_connected")
async def on_client_connected(transport, participant):
    context.add_message({"role": "system", "content": "You are a friendly AI avatar powered by Tavus..."})
    context.add_message({"role": "user", "content": "Please greet the user warmly and introduce yourself as an AI avatar."})
    await task.queue_frames([LLMRunFrame()])

@transport.event_handler("on_client_disconnected")
async def on_client_disconnected(transport, participant):
    await task.cancel()
```

---

### FastAPI server

```
POST /api/avatar-webrtc/start
      │
      ├── create_conversation()  → conversation_id, conversation_url
      ├── asyncio.create_task(run_bot(conversation_url))
      │   _bot_procs[f"08:{conversation_id}"] = task
      └── return { conversation_id, conversation_url }

POST /api/avatar-webrtc/stop?conversation_id=...
      │
      ├── task.cancel()
      └── end_conversation(conversation_id)
```

The only difference from Example 07's server: routes are `/api/avatar-webrtc/...` instead of `/api/avatar-iframe/...`, and the `_bot_procs` key is prefixed `"08:"` to avoid collisions if both examples run in the same process.

---

### React frontend

```
TavusAvatarWebRTC.tsx  state machine
      │
      ├── idle     →  "Start Avatar" button
      ├── loading  →  POST /api/avatar-webrtc/start in flight
      ├── joining  →  "Joining Daily.co room…" + connection info label
      ├── active   →  connection info label
      │               <video> element (avatar stream)
      │               "Stop Avatar" button
      └── error    →  error message + "Retry"
```

```ts
// backendClient.ts
startAvatarWebRTC()                     // POST /api/avatar-webrtc/start → { conversation_id, conversation_url }
stopAvatarWebRTC(conversation_id)       // POST /api/avatar-webrtc/stop?conversation_id=...
```

```tsx
// aspect-ratio video container with overlay placeholder
<div className="relative bg-gray-900 rounded-xl overflow-hidden aspect-video max-w-2xl">
  <video ref={videoRef} autoPlay playsInline className="w-full h-full object-cover" />
  <div className="absolute inset-0 flex items-center justify-center pointer-events-none">
    <p className="text-gray-600 text-sm">Waiting for avatar video track…</p>
  </div>
</div>
```

The overlay placeholder disappears automatically once the `<video>` element has a `srcObject` — no explicit conditional needed.

---

### What's different from Example 07

| | Example 07 | Example 08 |
|---|---|---|
| Frontend join method | `<iframe src={conversation_url}>` | `daily-js` `createCallObject()` + `call.join()` |
| Avatar rendering | Inside Tavus iframe | Plain `<video>` element |
| UI control | Tavus-managed chrome | Fully custom |
| `audioSource` | Captured by iframe | Captured by `daily-js` |
| Backend | Identical | Identical (same `run_bot`, same pipeline) |
| Routes | `/api/avatar-iframe/...` | `/api/avatar-webrtc/...` |
| New dependencies | None | `@daily-co/daily-js` npm package |

This is a pure frontend change — the backend does not change at all.

---

### Key files

| File | Purpose |
|------|---------|
| `backend/main.py` | FastAPI server — `/api/avatar-webrtc/start` + `/stop` routes + bot pipeline (identical to 07) |
| `backend/api/tavus.py` | `create_conversation`, `end_conversation` Tavus REST helpers |
| `backend/api/google_calendar.py` | Calendar tool functions and `CALENDAR_TOOLS` schema |
| `web-app/src/components/TavusAvatarWebRTC.tsx` | `daily-js` WebRTC lifecycle, video track subscription, `<video>` render |
| `web-app/src/api/backendClient.ts` | `startAvatarWebRTC` / `stopAvatarWebRTC` HTTP calls |
| `.env.example` | Template for all required env vars |
