# Example 04 — WebSocket Transport + Flutter

A Pipecat voice + calendar bot that replaces Daily.co with a raw **WebSocket transport**. The bot runs as an always-on server process; the Flutter mobile app connects directly via WebSocket and communicates using Pipecat's Protobuf frame serializer. A live transcript is pushed to Firebase Realtime Database via the same observer pattern as Example 03.

## Project Structure

```
pipecate-demo-examples/
├── backend/
│   ├── main.py                         # FastAPI app + WebSocket bot (always-on)
│   ├── requirements.txt
│   └── api/
│       ├── google_calendar.py          # Google Calendar tool functions + tool list
│       └── firebase_observer.py        # FirebaseTranscriptObserver
├── mobile-app/                         # Flutter app (connects via WebSocket)
│   └── ...
├── web-app/
│   └── src/
│       ├── App.tsx                               # Composes sidebar + main (no router)
│       ├── api/backendClient.ts
│       └── components/WebSocketFlutter.tsx       # Dashboard: WS URL + transcript; WebSocketTranscriptPanel sidebar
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
| `GOOGLE_CALENDAR_CREDENTIALS` | Google Cloud Console → Service Account JSON (single-line string) |
| `GOOGLE_CALENDAR_ID` | `primary` or your shared calendar ID |
| `FIREBASE_SERVICE_ACCOUNT` | Firebase Console → Service Account JSON (single-line string) |
| `VITE_FIREBASE_DATABASE_URL` | Firebase Console → Realtime Database URL |
| `WS_BOT_HOST` | *(optional)* LAN IP override — auto-detected if not set |

No `DAILY_API_KEY` needed — this example uses WebSocket transport only.

### 2. Backend

```bash
cd backend
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 7860 --reload
```

### 3. Web dashboard

```bash
cd web-app
npm install
npm run dev
```

Open http://localhost:5173 — the dashboard shows the WebSocket URL and session ID.

### 4. Flutter app

Open the `mobile-app/` folder in Android Studio or VS Code. The app fetches the WebSocket URL and session ID from the backend (`GET /api/websocket-bot/info`) and connects automatically.

---

## How it works

1. Backend starts — the WebSocket bot launches immediately as a background task (no "Start" button needed)
2. Open the web dashboard — copy the WebSocket URL or let the Flutter app fetch it automatically
3. Open the Flutter app on a device on the same LAN — it connects to the WebSocket and the bot greets you
4. Speak into the phone — Pipecat pipeline runs on the server; TTS audio streams back over WebSocket
5. The transcript panel on the web dashboard updates in real time via Firebase

---

## Walkthrough

### The big picture

```
┌──────────────────────────────────────────────────────────────────┐
│  Flutter app  (mobile)                                           │
│  fetches GET /api/websocket-bot/info → { ws_url, session_id }   │
│  connects ws://host:8765  via Pipecat Protobuf protocol          │
└──────────────────────────────────────────────────────────────────┘
                                │  WebSocket (Protobuf frames)
                                ▼
┌──────────────────────────────────────────────────────────────────┐
│  Backend  (main.py)                                              │
│  WebsocketServerTransport  listening on :8765                    │
│                                                                  │
│  Bot pipeline  (always-on, started at app startup)               │
│  WebsocketServerTransport.input()                                │
│       │  AudioRawFrame (Protobuf-decoded)                        │
│       ▼                                                          │
│  SileroVAD → STT → LLM (+tools) → TTS                           │
│       │                                                          │
│  WebsocketServerTransport.output()                               │
│       │  AudioRawFrame → Protobuf → WAV header added             │
│       ▼                                                          │
│  Flutter app plays TTS audio                                     │
│                                                                  │
│  FirebaseTranscriptObserver  →  Firebase Realtime DB             │
└──────────────────────────────────────────────────────────────────┘
                                │
                                ▼  Firebase
┌──────────────────────────────────────────────────────────────────┐
│  Browser (React)                                                 │
│  WebSocketFlutter.tsx  — shows ws_url + session_id               │
│  auto-subscribes Firebase → live transcript panel                │
└──────────────────────────────────────────────────────────────────┘
```

---

### Session lifecycle

```
App startup                 FastAPI                 Flutter app
      │                        │                        │
      │  lifespan()            │                        │
      │  start_ws_bot()        │                        │
      │  launch asyncio task ──►                        │
      │  bot listens on :8765  │                        │
      │                        │                        │
                               │◄── GET /info ──────────│
                               │── { ws_url, session_id }►
                               │                        │
                               │             ws://host:8765
                               │◄── WebSocket connect ──│
      │                        │                        │
      │  on_client_connected ──►                        │
      │  queue greeting prompt │                        │
      │                        │                        │
      │  [conversation loop]   │                        │
      │                        │                        │
                               │◄── POST /reset ────────│  (optional new session)
                               │  cancel old task       │
                               │  start new task        │
                               │── { ws_url, session_id }►
```

The bot starts once at app startup (in `lifespan`) — no per-session HTTP call to create a room. `POST /reset` cancels the current pipeline and starts a fresh one with a new session ID.

---

### The Pipecat pipeline

```
WebsocketServerTransport.input()   ← Protobuf frames from Flutter
      │
      │  AudioRawFrame  (decoded from ProtobufFrameSerializer)
      ▼
[SileroVAD inside transport]  (stop_secs=0.8)
      │
      ▼
OpenAISTTService  (Whisper)        → TranscriptionFrame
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
                                      │  AudioRawFrame chunks
                                      ▼
                         WebsocketServerTransport.output()
                                      │  Protobuf + WAV header
                                      ▼
                              Flutter app plays audio
```

```python
transport = WebsocketServerTransport(
    host=host,
    port=port,
    params=WebsocketServerParams(
        audio_in_enabled=True,
        audio_out_enabled=True,
        add_wav_header=True,
        vad_enabled=True,
        vad_analyzer=SileroVADAnalyzer(params=VADParams(stop_secs=0.8)),
        serializer=ProtobufFrameSerializer(),
    ),
)
```

`add_wav_header=True` prepends a WAV header to each outgoing audio chunk so the Flutter audio player can decode it without knowing the sample rate in advance. `ProtobufFrameSerializer` is Pipecat's binary frame protocol used for efficient audio streaming over WebSocket.

---

### Key components

#### Transport — `WebsocketServerTransport`

```
Flutter app  (WebSocket client)
      │  Protobuf binary frames
      ▼
WebsocketServerTransport  (server listening on host:port)
      ├── input()   → decodes Protobuf → AudioRawFrame into pipeline
      ├── SileroVAD → gates pipeline at speech boundaries
      └── output()  ← encodes AudioRawFrame → Protobuf + WAV header → client
```

This replaces `DailyTransport` entirely. No Daily.co room is created. The bot is a plain TCP WebSocket server — any client that speaks the Protobuf protocol can connect.

---

#### Protobuf serializer

```
Outgoing:  AudioRawFrame  →  ProtobufFrameSerializer.serialize()  →  binary Protobuf
Incoming:  binary Protobuf →  ProtobufFrameSerializer.deserialize()  →  AudioRawFrame
```

```python
serializer=ProtobufFrameSerializer()
```

Pipecat's built-in Protobuf schema encodes frames as typed binary messages. The Flutter client uses the matching `pipecat_flutter` SDK which bundles the same Protobuf definitions.

---

#### STT, LLM, TTS

Identical to Example 03 — same `OpenAISTTService`, `OpenAILLMService` with `CALENDAR_TOOLS`, `CartesiaTTSService`, and `FirebaseTranscriptObserver`.

---

#### LAN IP detection

```
GET /api/websocket-bot/info
      │
      ▼
_lan_ip()
      ├── reads WS_BOT_HOST env var  (if set)
      └── else: connects UDP socket to 8.8.8.8:80 → reads local IP
      │
      ▼
{ ws_url: "ws://{ip}:8765", session_id: "..." }
```

```python
def _lan_ip() -> str:
    if host := os.getenv("WS_BOT_HOST"):
        return host
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.connect(("8.8.8.8", 80))
        return s.getsockname()[0]
```

This trick (connect a UDP socket to a public address, read the local IP assigned) works on most systems without actually sending any packets. The Flutter app uses this URL to connect to the same LAN host.

---

### Event handlers

```
WebSocket event                     Action
─────────────────────────────────   ────────────────────────────────────────────────
on_client_connected            →    queue greeting LLMMessagesFrame
                                    bot speaks first

on_client_disconnected         →    session_ref.child("status").set("ended")
                                    task.cancel()
```

```python
@transport.event_handler("on_client_connected")
async def on_client_connected(transport, websocket):
    messages.append({"role": "user", "content": 'Say: "Hi! I\'m connected over WebSocket. What can I help you with?"'})
    await task.queue_frames([LLMMessagesFrame(messages)])

@transport.event_handler("on_client_disconnected")
async def on_client_disconnected(transport, websocket):
    session_ref.child("status").set("ended")
    await task.cancel()
```

Unlike the Daily examples, there is no `capture_participant_transcription` call — WebSocket transport handles audio directly from the client stream; no per-participant transcription setup is needed.

---

### FastAPI server

```
App startup (lifespan)
      │
      ├── aiohttp.ClientSession
      └── start_ws_bot()  →  asyncio.create_task(run_bot(host, WS_PORT, session_id))
                             bot immediately listens on :8765

GET /api/websocket-bot/info
      └── return { ws_url, session_id }

POST /api/websocket-bot/reset
      │
      ├── cancel existing bot task
      ├── session_id = uuid4().hex
      └── asyncio.create_task(run_bot(...))  →  return { ws_url, session_id }
```

```python
@asynccontextmanager
async def lifespan(app: FastAPI):
    global _http_session
    _http_session = aiohttp.ClientSession()
    _start_ws_bot()   # bot starts immediately — no "Start Bot" HTTP call needed
    yield
    await _http_session.close()
```

The key architectural difference from Examples 01–03: the bot is launched once at startup, not per HTTP request. This matches the always-on nature of a WebSocket server.

---

### React frontend (web dashboard)

```
App.tsx
  ├── <WebSocketTranscriptPanel messages={messages} />   ← left sidebar
  └── <main>
        <WebSocketFlutter onMessages={setMessages} />    ← right panel
      </main>
```

`App.tsx` owns the `messages` state array and passes it down as props — `WebSocketFlutter` populates it via `onMessages`, `WebSocketTranscriptPanel` renders it. No React Router; there is only one page.

```
WebSocketFlutter.tsx
      │
      ├── mount  →  GET /api/websocket-bot/info  →  { ws_url, session_id }
      │
      ├── display  →  WebSocket URL + session ID + "Bot is running" indicator
      │
      ├── "New Session" button  →  POST /api/websocket-bot/reset
      │                           →  new { ws_url, session_id }
      │
      └── auto-subscribe Firebase sessions/{session_id}/messages
               →  live transcript panel (same as Example 03)
```

```ts
// backendClient.ts
getWebSocketBotInfo()   // GET /api/websocket-bot/info  → { ws_url, session_id }
resetWebSocketBot()     // POST /api/websocket-bot/reset → { ws_url, session_id }
```

The web app doesn't start or stop the bot — it just observes. The transcript panel updates automatically via Firebase. There is no iframe — the Flutter app is the audio client, not the browser.

---

### What's different from Example 03

| | Example 03 | Example 04 |
|---|---|---|
| Transport | `DailyTransport` (WebRTC) | `WebsocketServerTransport` (TCP WebSocket) |
| Audio client | Browser Daily iframe | Flutter mobile app |
| Bot startup | Per HTTP `/start` request | Once at app startup (lifespan) |
| Serializer | *(none — Daily handles it)* | `ProtobufFrameSerializer` |
| `add_wav_header` | N/A | `True` — Flutter audio player needs WAV headers |
| API routes | `/start`, `/stop` | `/info` (GET), `/reset` (POST) |
| No Daily room | No | No `DAILY_API_KEY` needed |
| Session ID | Server-generated per call | Server-generated at startup / reset |
| Web UI | Start/Stop + iframe | Status dashboard + "New Session" |

---

### Key files

| File | Purpose |
|------|---------|
| `backend/main.py` | FastAPI server — lifespan (bot startup), `/info` + `/reset` routes, `run_bot` pipeline |
| `backend/api/firebase_observer.py` | `FirebaseTranscriptObserver` + Firebase init helpers |
| `backend/api/google_calendar.py` | Calendar tool functions and `CALENDAR_TOOLS` schema |
| `mobile-app/` | Flutter app — fetches WS URL, connects via `pipecat_flutter` SDK, plays TTS audio |
| `web-app/src/App.tsx` | Root layout — composes `WebSocketTranscriptPanel` sidebar + `WebSocketFlutter` main panel |
| `web-app/src/components/WebSocketFlutter.tsx` | Web dashboard — WS URL display, New Session button, Firebase transcript; exports `WebSocketTranscriptPanel` |
| `web-app/src/api/backendClient.ts` | `getWebSocketBotInfo` / `resetWebSocketBot` HTTP calls |
| `.env.example` | Template for all required env vars |
