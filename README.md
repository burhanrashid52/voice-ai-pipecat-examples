# Example 06 — Recall.ai: Meeting Bot

A Pipecat bot that joins any **Zoom, Google Meet, or Microsoft Teams** call via [Recall.ai](https://recall.ai). Recall sends the meeting's mixed audio to our FastAPI WebSocket endpoint as JSON events. A custom `RecallFrameSerializer` bridges Recall's audio format into Pipecat's frame system. The live transcript appears in the web dashboard via Firebase.

## Project Structure

```
pipecate-demo-examples/
├── backend/
│   ├── main.py                         # FastAPI app + Recall routes + bot pipeline
│   ├── requirements.txt
│   └── api/
│       ├── recall.py                   # Recall.ai REST helpers (send_bot, status, remove)
│       ├── google_calendar.py          # Google Calendar tool functions + tool list
│       └── firebase_observer.py        # FirebaseTranscriptObserver
├── web-app/
│   └── src/
│       ├── App.tsx                                # Composes sidebar + main (no router)
│       ├── api/backendClient.ts
│       └── components/
│           ├── RecallMeeting.tsx                  # Meeting URL input + status; exports RecallTranscriptPanel
│           └── ObserversUI.tsx                    # Message type used by App.tsx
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
| `RECALLAI_API_KEY` | [Recall Dashboard](https://app.recall.ai) → Settings → API Keys |
| `RECALLAI_REGION` | `us-west-2` (default) or your Recall region |
| `PUBLIC_WS_BASE_URL` | Publicly reachable WSS URL for your server (Recall needs to reach it) |
| `GOOGLE_CALENDAR_CREDENTIALS` | Google Cloud Console → Service Account JSON (single-line) |
| `GOOGLE_CALENDAR_ID` | `primary` or your shared calendar ID |
| `FIREBASE_SERVICE_ACCOUNT` | Firebase Console → Service Account JSON (single-line) |
| `VITE_FIREBASE_DATABASE_URL` | Firebase Console → Realtime Database URL |

#### Public URL requirement

Recall.ai needs to reach your WebSocket endpoint to stream audio. Use [ngrok](https://ngrok.com) or similar during development:

```bash
ngrok http 7860
# Copy the wss URL → PUBLIC_WS_BASE_URL (e.g. wss://abc123.ngrok.io)
```

### 2. Backend

```bash
cd backend
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --port 7860 --reload
```

### 3. Web dashboard

```bash
cd web-app
npm install
npm run dev
```

Open http://localhost:5173, paste a meeting URL, and click **Send Bot to Meeting**.

---

## How it works

1. Paste a Zoom/Meet/Teams URL and click **Send Bot to Meeting**
2. Backend calls Recall REST API to deploy a bot to that meeting
3. The web dashboard polls Recall every 3 seconds until the bot shows `in_call`
4. Once in the call, Recall opens a WebSocket to `/api/meeting-bot/ws/{session_id}` and starts streaming the meeting's mixed audio
5. Pipecat processes audio through the pipeline: STT → LLM (+calendar tools) → TTS
6. Live transcript appears in the sidebar via Firebase
7. Click **Remove Bot from Meeting** to end the session

---

## Walkthrough

### The big picture

```
┌─────────────────────────────────────────────────────────────────────┐
│  Browser (React)                                                    │
│  RecallMeeting.tsx  ──POST /api/meeting-bot/start──►                │
│  polls GET /api/meeting-bot/status/{id}                             │
│  subscribes Firebase → transcript panel                             │
└─────────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│  FastAPI  (main.py)                                                 │
│  1. send_bot_to_meeting(meeting_url, ws_url)  → Recall REST API    │
│  2. recall_bot_id, session_id  ──────────────────────────────────► │
└─────────────────────────────────────────────────────────────────────┘
                                │
                                ▼  Recall deploys bot to meeting
┌─────────────────────────────────────────────────────────────────────┐
│  Zoom / Google Meet / Teams                                         │
│  "PipecatBot" joins the call                                        │
│  Recall starts streaming mixed audio                                │
└─────────────────────────────────────────────────────────────────────┘
                                │  WS: audio_mixed_raw.data events
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│  FastAPI  WS /api/meeting-bot/ws/{session_id}                       │
│  Recall connects here                                               │
│                                                                     │
│  FastAPIWebsocketTransport.input()                                  │
│       │  JSON: { event: "audio_mixed_raw.data",                     │
│       │          data: { data: { buffer: "<base64 PCM>" } } }       │
│       ▼  RecallFrameSerializer.deserialize()                        │
│       │  InputAudioRawFrame  (16 kHz mono PCM)                      │
│       ▼                                                             │
│  STT → LLM (+tools) → TTS                                          │
│       │  AudioRawFrame                                              │
│       ▼  RecallFrameSerializer.serialize()  →  JSON (audio_output)  │
│  FastAPIWebsocketTransport.output()                                 │
│       │  (dropped if no client is listening — focus is on STT/LLM) │
│                                                                     │
│  FirebaseTranscriptObserver → Firebase → web dashboard              │
└─────────────────────────────────────────────────────────────────────┘
```

---

### Session lifecycle

```
Browser                 FastAPI                 Recall API              Meeting
   │                       │                        │                       │
   │── POST /start ────────►                        │                       │
   │   meeting_url=...      │                        │                       │
   │                       │── POST /api/v1/bot/ ───►                       │
   │                       │   meeting_url + ws_url  │                      │
   │                       │◄── { id: recall_bot_id }│                      │
   │◄── { recall_bot_id,   │                        │                       │
   │      session_id } ────│                        │                       │
   │                       │                        │── bot joins ──────────►
   │  poll every 3s ───────►                        │                       │
   │  GET /status/{id}     │── GET /api/v1/bot/{id} ►                       │
   │◄── { status, in_call }│◄── status_changes ─────│                       │
   │  (repeat until in_call=true)                   │                       │
   │  subscribe Firebase                            │                       │
   │                       │                        │── WS connect ─────────►
   │                       │  FastAPIWebsocket.accept()                     │
   │                       │  run_recall_bot(ws, session_id)                │
   │  [transcript flows via Firebase ←── observer ─── pipeline]            │
   │                       │                        │                       │
   │── POST /stop ─────────►                        │                       │
   │   recall_bot_id=...   │── POST /bot/{id}/leave_call/ ──────────────────►
   │◄── { stopped } ───────│                        │                       │
```

---

### The Pipecat pipeline

```
FastAPIWebsocketTransport.input()   ← Recall.ai WebSocket
      │
      │  JSON: { event: "audio_mixed_raw.data",
      │          data.data.buffer: "<base64 16kHz PCM>" }
      │
      ▼  RecallFrameSerializer.deserialize()
      │  InputAudioRawFrame  (16 kHz mono PCM)
      ▼
[SileroVAD via LLMContextAggregatorPair]
      │
      ▼
OpenAISTTService  (Whisper)         → TranscriptionFrame
      │
      ▼
context_aggregator.user()
      │
      ▼
OpenAILLMService  (GPT-4o + CALENDAR_TOOLS)
      │
      ├──[tool call]──────────► Calendar API → result_callback
      └──[text chunks]────────► CartesiaTTSService
                                      │
                                      │  AudioRawFrame
                                      ▼
                    RecallFrameSerializer.serialize()
                                      │  JSON: audio_output.data (base64)
                                      ▼
                    FastAPIWebsocketTransport.output()
                                      │  (dropped if no listener — that's fine)
```

```python
transport = FastAPIWebsocketTransport(
    websocket=websocket,
    params=FastAPIWebsocketParams(
        audio_in_enabled=True,
        audio_out_enabled=True,
        add_wav_header=False,
        serializer=RecallFrameSerializer(),
    ),
)
```

Note: **no VAD on the transport** — for the Recall example, VAD is handled via `LLMContextAggregatorPair` with `LLMUserAggregatorParams(vad_analyzer=...)` instead of being embedded in the transport params. This is an alternative configuration pattern for pipelines where the transport does not natively support VAD.

---

### Key components

#### Custom serializer — `RecallFrameSerializer`

```
Incoming (deserialize):
  JSON { event: "audio_mixed_raw.data",
         data: { data: { buffer: "<base64>" } } }
      │
      ▼
  base64.b64decode(buffer)  →  raw PCM bytes (16 kHz mono)
      │
      ▼
  InputAudioRawFrame(audio=pcm, sample_rate=16000, num_channels=1)

Outgoing (serialize):
  InputAudioRawFrame
      │
      ▼
  base64.b64encode(frame.audio)
      │
      ▼
  JSON { event: "audio_output.data",
         data: { buffer, sample_rate, num_channels } }
  (returned; dropped by transport if no WebSocket client is listening)
```

```python
class RecallFrameSerializer(FrameSerializer):
    SAMPLE_RATE = 16000
    CHANNELS = 1

    async def deserialize(self, data: str | bytes) -> Frame | None:
        msg = json.loads(data)
        if msg.get("event") != "audio_mixed_raw.data":
            return None
        pcm_bytes = base64.b64decode(msg["data"]["data"]["buffer"])
        return InputAudioRawFrame(audio=pcm_bytes, sample_rate=self.SAMPLE_RATE, num_channels=self.CHANNELS)

    async def serialize(self, frame) -> str | bytes | None:
        if not isinstance(frame, InputAudioRawFrame):
            return None
        b64 = base64.b64encode(frame.audio).decode("ascii")
        return json.dumps({"event": "audio_output.data", "data": {"buffer": b64, ...}})
```

This is the core showcase of Example 06: a custom serializer is all you need to bridge any third-party audio source into the Pipecat pipeline. The pipeline stages (STT, LLM, TTS, observer) don't change at all.

---

#### Recall REST helper (`backend/api/recall.py`)

```
send_bot_to_meeting(http_session, meeting_url, ws_url, bot_name)
      │
      ▼
POST https://{region}.recall.ai/api/v1/bot/
      {
        meeting_url,
        bot_name,
        recording_config: {
          audio_mixed_raw: {},
          realtime_endpoints: [{ type: "websocket", url: ws_url, events: ["audio_mixed_raw.data"] }]
        }
      }
      │
      ▼
{ id: recall_bot_id, ... }

get_bot_status(http_session, recall_bot_id)
      │
      ▼
GET .../api/v1/bot/{id}/  →  { status_changes: [...] }
      │
      ▼
current_status = status_changes[-1].code
in_call = current_status in ("in_call_not_recording", "in_call_recording", "recording")

remove_bot(http_session, recall_bot_id)
      │
      ▼
POST .../api/v1/bot/{id}/leave_call/
```

The `realtime_endpoints` configuration is what tells Recall to open a WebSocket to our server and stream `audio_mixed_raw.data` events. Without this config, Recall would only record — it wouldn't stream audio to us in real time.

---

### Event handlers

```
WebSocket event                     Action
─────────────────────────────────   ──────────────────────────────────────────────────
on_client_disconnected         →    session_ref.child("status").set("ended")
                                    task.cancel()
```

There is no `on_client_connected` handler — Recall starts streaming audio immediately when the WebSocket connects, so no greeting prompt is needed. The LLM waits for speech input from the meeting before responding.

---

### FastAPI server

```
POST /api/meeting-bot/start?meeting_url=...&recall_bot_name=...
      │
      ├── session_id = uuid4().hex
      ├── ws_url = PUBLIC_WS_BASE_URL + /api/meeting-bot/ws/{session_id}
      ├── send_bot_to_meeting(meeting_url, ws_url)  → recall_bot_id
      ├── _recall_sessions[recall_bot_id] = { session_id, stop_event, pipeline_task }
      └── return { recall_bot_id, session_id }

GET /api/meeting-bot/status/{recall_bot_id}
      │
      ├── get_bot_status(recall_bot_id)
      └── return { status, session_id, in_call }

POST /api/meeting-bot/stop?recall_bot_id=...
      │
      ├── session["stop_event"].set()
      └── remove_bot(recall_bot_id)

WS /api/meeting-bot/ws/{session_id}
      │
      ├── accept WebSocket
      └── run_recall_bot(websocket, session_id)
```

---

### React frontend

```
App.tsx
  ├── <RecallTranscriptPanel messages={messages} />   ← left sidebar
  └── <main>
        <RecallMeeting onMessages={setMessages} />     ← right panel
      </main>
```

`App.tsx` owns the `messages` state array (typed as `Message[]` from `ObserversUI.tsx`). `RecallMeeting` calls `onMessages` as the Firebase transcript updates; `RecallTranscriptPanel` renders the sidebar. No React Router; there is only one page.

```
RecallMeeting.tsx  state machine
      │
      ├── idle      →  meeting URL input + "Send Bot to Meeting"
      ├── starting  →  "Creating Recall.ai bot…"
      ├── joining   →  yellow pulse + bot status + poll every 3s + "Cancel"
      ├── active    →  green pulse + Recall/session IDs + "Remove Bot" button
      │               Firebase subscription active → transcript panel
      └── error     →  error message + "Try Again"
```

```ts
// backendClient.ts
startMeetingBot(meetingUrl, botName?)   // POST /api/meeting-bot/start
getMeetingBotStatus(recallBotId)        // GET  /api/meeting-bot/status/{id}
stopMeetingBot(recallBotId)             // POST /api/meeting-bot/stop
```

The browser polls `getMeetingBotStatus` every 3 seconds until `in_call=true`, then subscribes to Firebase and shows the transcript. The polling loop is cleared as soon as the bot is confirmed in the meeting.

---

### What's different from Example 05

| | Example 05 | Example 06 |
|---|---|---|
| Transport | `FastAPIWebsocketTransport` + Twilio | `FastAPIWebsocketTransport` + Recall |
| Serializer | `TwilioFrameSerializer` (mulaw) | `RecallFrameSerializer` (base64 PCM) |
| Who connects to our WS | Twilio | Recall.ai |
| Session start | `POST /call` → Twilio places phone call | `POST /start` → Recall joins meeting |
| Audio source | Callee's phone (8 kHz mulaw) | Meeting mixed audio (16 kHz PCM) |
| New env vars | `TWILIO_*`, `PUBLIC_BASE_URL` | `RECALLAI_API_KEY`, `RECALLAI_REGION` |
| Status polling | None (Twilio webhook-driven) | Browser polls `/status` every 3s |
| Web UI | Phone number input + hang up | Meeting URL input + joining status |

---

### Key files

| File | Purpose |
|------|---------|
| `backend/main.py` | FastAPI server — `/start`, `/status`, `/stop`, `/ws` routes + bot pipeline |
| `backend/api/recall.py` | `send_bot_to_meeting`, `get_bot_status`, `remove_bot` Recall REST helpers |
| `backend/api/firebase_observer.py` | `FirebaseTranscriptObserver` + Firebase init helpers |
| `backend/api/google_calendar.py` | Calendar tool functions and `CALENDAR_TOOLS` schema |
| `web-app/src/App.tsx` | Root layout — composes `RecallTranscriptPanel` sidebar + `RecallMeeting` main panel |
| `web-app/src/components/RecallMeeting.tsx` | Meeting URL input, joining status, polling; exports `RecallTranscriptPanel` |
| `web-app/src/components/ObserversUI.tsx` | `Message` type shared with `App.tsx` |
| `web-app/src/api/backendClient.ts` | `startMeetingBot` / `getMeetingBotStatus` / `stopMeetingBot` HTTP calls |
| `.env.example` | Template for all required env vars |
