# Example 04 — WebSocket Transport + Flutter

A Pipecat voice + calendar bot that replaces Daily.co with a raw **WebSocket transport**. The bot runs as an always-on server process; a **Flutter mobile app** connects directly via WebSocket and communicates using Pipecat's Protobuf frame serializer. A live transcript is pushed to Firebase Realtime Database via the same observer pattern as Example 03.

## Project Structure

```
voice-ai-pipecat-examples/
├── backend/
│   ├── main.py                         # FastAPI app + always-on WebSocket bot pipeline
│   ├── requirements.txt
│   └── api/
│       ├── google_calendar.py          # Google Calendar tool functions + CALENDAR_TOOLS schema
│       └── firebase_observer.py        # FirebaseTranscriptObserver + Firebase init helpers
├── mobile-app/                         # Flutter app
│   ├── lib/
│   │   ├── main.dart                   # App entry point — loads config, inits Firebase
│   │   ├── screens/
│   │   │   └── websocket_screen.dart   # Main screen — connection state machine + transcript UI
│   │   ├── services/
│   │   │   ├── app_config.dart         # Loads backend URL + Firebase options from config.json
│   │   │   ├── backend_client.dart     # GET /api/websocket-bot/info HTTP call
│   │   │   ├── pipecat_websocket.dart  # WebSocket + mic + speaker + echo gate
│   │   │   └── firebase_transcript.dart# Firebase Realtime DB subscription → message stream
│   │   ├── widgets/
│   │   │   └── waveform_widget.dart    # Animated bar waveform driven by audio level
│   │   └── proto/
│   │       └── frames.pb.dart          # Hand-rolled Protobuf encoder/decoder (AudioRawFrame)
│   ├── assets/
│   │   ├── config.example.json         # Template — copy to config.json and fill in values
│   │   └── config.json                 # Gitignored — backend URL + Firebase options
│   └── pubspec.yaml
├── web-app/
│   └── src/
│       ├── App.tsx                     # Root layout — transcript sidebar + main dashboard
│       ├── api/backendClient.ts        # getWebSocketBotInfo / resetWebSocketBot
│       └── components/
│           └── WebSocketFlutter.tsx    # Bot status dashboard + New Session; exports WebSocketTranscriptPanel
└── .env.example
```

## Setup

### 1. Configure environment

```bash
cp .env.example .env
# Fill in your API keys in .env
```

**Required keys:**

| Key | Where to get it |
|-----|-----------------|
| `OPENAI_API_KEY` | [OpenAI Platform](https://platform.openai.com/api-keys) |
| `CARTESIA_API_KEY` | [Cartesia Dashboard](https://play.cartesia.ai) → API Keys |
| `CARTESIA_VOICE_ID` | Cartesia Dashboard → Voices → pick a voice → copy ID |
| `GOOGLE_CALENDAR_CREDENTIALS` | Google Cloud Console → Service Account JSON (single-line string) |
| `GOOGLE_CALENDAR_ID` | `primary` or your shared calendar ID |
| `FIREBASE_SERVICE_ACCOUNT` | Firebase Console → Project Settings → Service Accounts → Generate key (JSON, single line) |
| `VITE_FIREBASE_DATABASE_URL` | Firebase Console → Realtime Database → copy the URL |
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

The bot launches immediately at startup on port `8765`. The FastAPI HTTP server runs on port `7860`.

### 3. Web dashboard

```bash
cd web-app
npm install
npm run dev
```

Open http://localhost:5173 — the dashboard shows the WebSocket URL, session ID, and a live transcript panel.

### 4. Flutter app

1. Copy `mobile-app/assets/config.example.json` → `mobile-app/assets/config.json`
2. Fill in `backend_url` (e.g. `http://192.168.1.x:7860`) and your Firebase iOS options
3. For Android, place your `google-services.json` in `mobile-app/android/app/`
4. Open `mobile-app/` in Android Studio or VS Code and run on a device on the same LAN

The app fetches the WebSocket URL from `GET /api/websocket-bot/info` and connects automatically.

---

## How it works

1. Backend starts — the WebSocket bot launches immediately as a background task (no "Start" button needed)
2. Open the web dashboard — it shows the WebSocket URL and session ID; the transcript panel subscribes to Firebase
3. Open the Flutter app on a device on the same LAN — it fetches the WebSocket URL and connects automatically
4. The bot greets you immediately upon connection
5. Speak into the phone — raw PCM audio streams to the server over WebSocket as Protobuf frames
6. Pipecat pipeline runs on the server; TTS audio streams back as Protobuf + WAV chunks
7. The transcript panel on both the web dashboard and the Flutter app updates in real time via Firebase

---

## Walkthrough

### The big picture

```
┌──────────────────────────────────────────────────────────────────────┐
│  Flutter app  (mobile)                                               │
│                                                                      │
│  1. AppConfig.load()  →  reads assets/config.json                    │
│  2. GET /api/websocket-bot/info  →  { ws_url, session_id }           │
│  3. WebSocket connect  ws://host:8765                                │
│  4. AudioRecorder streams raw PCM  →  Protobuf AudioRawFrame  →  WS  │
│  5. WS receives Protobuf + WAV  →  strip WAV header  →  PCM playback │
│  6. FirebaseTranscriptService  →  live transcript in-app             │
└──────────────────────────────────────────────────────────────────────┘
                │  WebSocket (Protobuf binary frames)
                ▼
┌──────────────────────────────────────────────────────────────────────┐
│  Backend  (main.py)                                                  │
│                                                                      │
│  FastAPI  :7860  →  GET /info, POST /reset                           │
│                                                                      │
│  WebsocketServerTransport  :8765  (always-on, started at lifespan)   │
│                                                                      │
│  Bot pipeline:                                                       │
│    WS input  →  SileroVAD  →  STT  →  LLM (+tools)  →  TTS  →  WS output │
│                                                                      │
│  FirebaseTranscriptObserver  →  Firebase Realtime DB                 │
└──────────────────────────────────────────────────────────────────────┘
                │
                ▼  Firebase Realtime Database
┌──────────────────────────────────────────────────────────────────────┐
│  Browser (React)  :5173                                              │
│                                                                      │
│  WebSocketFlutter.tsx  —  shows ws_url + session_id + bot status     │
│  WebSocketTranscriptPanel  —  auto-subscribes Firebase  →  live msgs │
└──────────────────────────────────────────────────────────────────────┘
```

---

### Session lifecycle

```
App startup              FastAPI :7860          Flutter app
     │                       │                       │
     │  lifespan()           │                       │
     │  _start_ws_bot()      │                       │
     │  asyncio.create_task  │                       │
     │  run_bot(:8765)       │                       │
     │  bot listens ...      │                       │
     │                       │                       │
                             │◄── GET /info ─────────│
                             │── { ws_url, session_id } ►
                             │                       │
                             │            ws://host:8765
                             │◄── WebSocket connect ─│
     │                       │                       │
     │  on_client_connected ─►                       │
     │  queue greeting        │                       │
     │                       │                       │
     │  [conversation loop]  │                       │
     │                       │                       │
                             │◄── POST /reset ───────│ (optional)
                             │  _stop_ws_bot()        │
                             │  _start_ws_bot()       │
                             │── { ws_url, session_id } ►
```

The bot starts once at app startup in `lifespan` — no per-session HTTP call to create a room. `POST /reset` cancels the current pipeline and starts a fresh one with a new session ID.

---

### The Pipecat pipeline

```
WebsocketServerTransport.input()   ← Protobuf AudioRawFrame from Flutter
      │
      │  AudioRawFrame  (decoded by ProtobufFrameSerializer)
      ▼
[SileroVAD inside transport]  (stop_secs=0.8)
      │  gates pipeline at speech boundaries
      ▼
OpenAISTTService  (Whisper)        → TranscriptionFrame
      │
      ▼
context_aggregator.user()
      │
      ▼
OpenAILLMService  (GPT-4o + CALENDAR_TOOLS)
      │
      ├──[tool call]────────► get_upcoming_events / create_event
      │                            → Calendar API result
      │
      └──[text chunks]──────► CartesiaTTSService
                                    │
                                    │  AudioRawFrame chunks
                                    ▼
                       WebsocketServerTransport.output()
                                    │  ProtobufFrameSerializer + WAV header
                                    ▼
                            Flutter app plays audio

observers=[FirebaseTranscriptObserver]  →  Firebase Realtime DB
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

`add_wav_header=True` prepends a 44-byte WAV header to every outgoing audio chunk so the Flutter audio player can decode sample rate and bit depth without prior configuration. `ProtobufFrameSerializer` is Pipecat's binary frame protocol — the Flutter app uses a matching hand-rolled encoder/decoder in `frames.pb.dart`.

---

### Key components

#### Transport — `WebsocketServerTransport`

```
Flutter app  (WebSocket client)
      │  binary Protobuf frames
      ▼
WebsocketServerTransport  (TCP WebSocket server on host:8765)
      ├── input()    decodes Protobuf → AudioRawFrame into pipeline
      ├── SileroVAD  gates pipeline — only passes frames during speech
      └── output()   encodes AudioRawFrame → Protobuf + WAV header → client
```

This replaces `DailyTransport` entirely. No Daily.co room is created. Any client that speaks the Pipecat Protobuf wire format can connect.

---

#### Protobuf wire format — `frames.pb.dart`

```
Outgoing (Flutter → server):
  raw PCM bytes  →  encodeAudioFrame(AudioRawFrame(...))  →  Protobuf binary

Incoming (server → Flutter):
  Protobuf binary  →  decodeAudioBytes()  →  WAV bytes
  WAV bytes  →  _stripWavHeader()  →  raw PCM  →  FlutterPcmSound.feed()
```

`frames.pb.dart` is a hand-rolled minimal Protobuf encoder/decoder — it only implements `AudioRawFrame` (field 2 inside a `Frame` oneof), matching the server-side schema exactly:

```
message AudioRawFrame { uint64 id=1; string name=2; bytes audio=3;
                        uint32 sample_rate=4; uint32 num_channels=5; }
message Frame { oneof frame { AudioRawFrame audio = 2; ... } }
```

---

#### Echo prevention — software half-duplex gate

```
Bot audio chunk arrives
      │
      ├── _botSpeaking = true
      ├── reset _echoTailTimer (300 ms)
      └── play PCM via FlutterPcmSound

Mic stream chunk arrives
      │
      ├── if (_botSpeaking) → DROP  ← mic gated while bot speaks + 300 ms tail
      └── else → encode Protobuf → send over WebSocket
```

`PipecatWebSocketService` implements a software half-duplex gate: while bot audio is playing (and for 300 ms after the last chunk), microphone data is silently dropped before it reaches the WebSocket. This prevents the bot from hearing its own voice through the phone speaker. The `record` package is also configured with `echoCancel: true` and `noiseSuppress: true` as a second layer.

---

#### LAN IP detection

```
GET /api/websocket-bot/info
      │
      ▼
_lan_ip()
      ├── reads WS_BOT_HOST env var  (if set, returns it directly)
      └── else: UDP socket connect to 8.8.8.8:80 → read local IP assigned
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

Connecting a UDP socket to a public address and reading the local socket name returns the machine's LAN IP without sending any packets. The Flutter app uses this URL to connect to the same LAN host — no manual IP configuration needed.

---

#### WebSocket event handlers

```
WebSocket event                     Action
──────────────────────────────────  ─────────────────────────────────────────────
on_client_connected             →   append greeting prompt to messages list
                                    await task.queue_frames([LLMMessagesFrame(messages)])
                                    bot speaks first

on_client_disconnected          →   session_ref.child("status").set("ended")
                                    await task.cancel()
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

Unlike the Daily examples, there is no `capture_participant_transcription` call — the WebSocket transport handles raw audio directly from the client stream.

---

#### Flutter screen — `WebSocketScreen`

```
_ScreenState machine
      │
      idle  ──── _start() ────────────────────────────────────────┐
      │                                                            │
      fetchingInfo  ←  GET /api/websocket-bot/info               │
      │                ↓                                          │
      connecting    ←  _wsService.connect(info.wsUrl)            │
      │                FirebaseTranscriptService(info.sessionId) │
      │                .messages.listen(...)                      │
      │                                                            │
      active        ←  connection established                     │
      │                ┌─────────────────────────────────┐        │
      │                │  _infoCard  (ws_url, session_id) │       │
      │                │  _waveformCard  (YOU | BOT bars) │       │
      │                │  Disconnect button               │       │
      │                │  _transcriptSection              │       │
      │                └─────────────────────────────────┘        │
      │                                                            │
      error  ────── _error message + Retry button ────────────────┘
```

`_localLevel` and `_remoteLevel` are `Stream<double>` from `PipecatWebSocketService` — driven by RMS amplitude of outgoing mic chunks and incoming bot audio respectively. `WaveformWidget` uses an `AnimationController` to animate 9 bars with a sine-wave idle motion when no audio is flowing.

---

#### Firebase observer — `FirebaseTranscriptObserver`

```
Pipecat frame                       Firebase write
─────────────────────────────────   ─────────────────────────────────────────
TranscriptionFrame (finalized)  →   buffer user text
UserStoppedSpeakingFrame        →   write { role:"user", text, ts } → push
LLMFullResponseStartFrame       →   reset bot text buffer
LLMTextFrame                    →   append to bot text buffer
LLMFullResponseEndFrame         →   write { role:"assistant", text, ts } → push
write_tool_result(name, result) →   write { role:"tool", text, ts } → push
```

The observer is attached to the `PipelineTask` via `observers=[observer]`. It sees every frame that flows through the pipeline — no frame interception or wrapping of service calls needed.

---

#### FastAPI server

```
App startup (lifespan)
      │
      ├── aiohttp.ClientSession()
      └── _start_ws_bot()  →  asyncio.create_task(run_bot("0.0.0.0", 8765, session_id))
                               bot immediately listens

GET /api/websocket-bot/info
      └── return { ws_url: "ws://{lan_ip}:8765", session_id }

POST /api/websocket-bot/reset
      │
      ├── _stop_ws_bot()    cancel existing task, wait for port to free
      ├── session_id = uuid4().hex
      └── _start_ws_bot()   →  return { ws_url, session_id }
```

`_stop_ws_bot()` polls the TCP port for up to 2 seconds (10 × 200 ms sleeps) to confirm the OS has released it before starting the new listener — this prevents "address already in use" errors on rapid resets.

---

#### React frontend (web dashboard)

```
App.tsx  (owns messages state)
  ├── <WebSocketTranscriptPanel messages={messages} />   ← left sidebar
  └── <main>
        <WebSocketFlutter onMessages={setMessages} />    ← right panel
      </main>
```

`WebSocketFlutter` mounts → fetches `GET /info` → auto-subscribes Firebase `sessions/{session_id}/messages` → calls `onMessages` on every snapshot. `WebSocketTranscriptPanel` renders the messages list with auto-scroll.

```
WebSocketFlutter.tsx
      │
      ├── mount  →  GET /api/websocket-bot/info  →  { ws_url, session_id }
      ├── display  →  green status dot, WebSocket URL, session ID
      ├── "New Session"  →  POST /api/websocket-bot/reset  →  new info
      └── useEffect([info])  →  Firebase onValue(sessions/{id}/messages)
                               →  onMessages(sorted messages)
```

The web dashboard does not start or stop the bot — it only observes. There is no audio iframe — the Flutter app is the sole audio client.

---

### What's different from Example 03

| | Example 03 | Example 04 |
|---|---|---|
| Transport | `DailyTransport` (WebRTC) | `WebsocketServerTransport` (TCP WebSocket) |
| Audio client | Browser Daily iframe | Flutter mobile app |
| Bot startup | Per HTTP `/start` request | Once at app startup (`lifespan`) |
| Serializer | *(none — Daily handles encoding)* | `ProtobufFrameSerializer` |
| `add_wav_header` | N/A | `True` — Flutter audio player needs WAV headers |
| Echo prevention | N/A (browser AEC) | Software half-duplex gate + Android AEC |
| API routes | `/start`, `/stop` | `/info` (GET), `/reset` (POST) |
| `DAILY_API_KEY` needed | Yes | No |
| Session ID | Per `/start` request | At startup; new one on `/reset` |
| Web UI | Start/Stop + Daily iframe | Status dashboard + "New Session" button |
| Mobile app | — | Flutter — mic recording + PCM playback + transcript |

---

### Key files

| File | Purpose |
|------|---------|
| `backend/main.py` | FastAPI server — `lifespan` (bot startup), `/info` + `/reset` routes, `run_bot` pipeline |
| `backend/api/firebase_observer.py` | `FirebaseTranscriptObserver` watching pipeline frames → Firebase writes |
| `backend/api/google_calendar.py` | Calendar tool functions and `CALENDAR_TOOLS` schema |
| `mobile-app/lib/main.dart` | Entry point — loads `AppConfig`, inits Firebase, runs `WebSocketScreen` |
| `mobile-app/lib/screens/websocket_screen.dart` | Connection state machine, waveform UI, transcript section |
| `mobile-app/lib/services/pipecat_websocket.dart` | WebSocket connection, mic recording, PCM playback, echo gate |
| `mobile-app/lib/services/firebase_transcript.dart` | Firebase `sessions/{id}/messages` → `Stream<List<TranscriptMessage>>` |
| `mobile-app/lib/services/backend_client.dart` | `GET /api/websocket-bot/info` → `WebSocketBotInfo` |
| `mobile-app/lib/services/app_config.dart` | Loads `config.json` — backend URL + Firebase iOS options |
| `mobile-app/lib/proto/frames.pb.dart` | Hand-rolled Protobuf encoder/decoder for `AudioRawFrame` |
| `mobile-app/lib/widgets/waveform_widget.dart` | Animated bar waveform driven by audio RMS level |
| `mobile-app/assets/config.example.json` | Template for `config.json` (gitignored) |
| `web-app/src/App.tsx` | Root layout — transcript sidebar + dashboard main panel |
| `web-app/src/components/WebSocketFlutter.tsx` | Bot status, New Session button, Firebase transcript; exports `WebSocketTranscriptPanel` |
| `web-app/src/api/backendClient.ts` | `getWebSocketBotInfo` / `resetWebSocketBot` |
| `.env.example` | Template for backend `.env` |
