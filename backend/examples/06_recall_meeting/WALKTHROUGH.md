# Example 06 — Recall.ai Meeting Bot: Walkthrough

> **Video:** [31:32 — Example 6: Join Meeting — Recall Custom Frame Serializers](https://www.youtube.com/watch?v=9lKkAXTh2vs&t=1892s)

## What This Example Shows

Pipecat is transport-agnostic, and its serializer abstraction means you can integrate **any** audio source that delivers frames in some custom format — you just write a serializer.

In this example, **Recall.ai** delivers meeting audio as JSON events over a WebSocket. Our `RecallFrameSerializer` decodes those events into `InputAudioRawFrame` objects and the rest of the pipeline is identical to all previous examples: STT → LLM → TTS → Firebase transcript.

TTS audio frames are serialized back as JSON on the same WebSocket connection. Any client listening on that socket can consume and play them. If nobody is listening, the frames are silently dropped — that's fine for this demo. The main point is the custom serializer, not the output path.

---

## How Recall.ai Audio I/O Actually Works

Unlike Daily.co or a simple WebSocket, Recall.ai has an asymmetric audio model:

| Direction | Protocol | Who initiates |
|-----------|----------|---------------|
| Meeting audio **→ us** (input) | WebSocket | Recall PUSHES to our endpoint |
| Our audio **→ meeting** (output) | REST POST | We POST base64 MP3 to Recall API |

### Input: Recall pushes audio to our WebSocket server

When creating the bot, we tell Recall where to send meeting audio via `recording_config.realtime_endpoints`:

```json
{
  "meeting_url": "https://meet.google.com/…",
  "bot_name": "PipecatBot",
  "recording_config": {
    "audio_mixed_raw": {},
    "realtime_endpoints": [
      {
        "type": "websocket",
        "url": "wss://our-server.example.com/api/06/ws/{session_id}",
        "events": ["audio_mixed_raw.data"]
      }
    ]
  }
}
```

Recall then connects to our WebSocket endpoint and sends JSON messages:

```json
{
  "event": "audio_mixed_raw.data",
  "data": {
    "data": {
      "buffer": "<base64-encoded PCM>",
      "timestamp": { "relative": 1.23, "absolute": "2024-01-01T00:00:00Z" }
    }
  }
}
```

**Audio format:** mono 16-bit signed little-endian PCM at 16 kHz.

### Output: TTS audio serialized as JSON on the same WebSocket

`RecallFrameSerializer.serialize()` converts outgoing TTS audio frames into JSON (same envelope format as input). Any client listening on this WebSocket can consume and play the audio. If nobody is listening, frames are dropped silently — which is fine. The demo is about the **transcript on the web UI**, not about playing audio back into the meeting.

---

## Architecture

```
┌──────────────────────────────────────────────────────────────────┐
│  Zoom / Google Meet / Teams meeting                              │
│  (participants speaking)                                         │
└───────────────────┬──────────────────────────────────────────────┘
                    │ (handled by Recall internally)
                    ▼
┌──────────────────────────────────────────────────────────────────┐
│  Recall.ai Bot (cloud)                                           │
│  - joins the meeting as a participant                            │
│  - pushes audio_mixed_raw.data WebSocket events to our server    │
│  - accepts MP3 audio via REST POST to play in the meeting        │
└───────────┬───────────────────────────┬──────────────────────────┘
            │ WS push (audio in)        │ REST POST (audio out)
            ▼                           ▲
┌──────────────────────────────────────────────────────────────────┐
│  FastAPI backend (app.py)                                        │
│                                                                  │
│  POST /api/06/start                                              │
│    → creates Recall bot with our WS endpoint as realtime target  │
│    → returns recall_bot_id + session_id                          │
│                                                                  │
│  GET  /api/06/status/{recall_bot_id}                             │
│    → polls Recall API for bot status (web app calls every 3s)    │
│                                                                  │
│  WS   /api/06/ws/{session_id}                (Recall connects)  │
│    → receives base64 PCM frames from Recall                      │
│    → decodes and pushes into audio_queue                         │
│    → runs Pipecat pipeline (via bot.py) in background asyncio    │
│                                                                  │
│  POST /api/06/stop                                               │
│    → signals pipeline stop + calls Recall leave_call             │
└───────────────────────────┬──────────────────────────────────────┘
                            │ asyncio task (no subprocess)
                            ▼
┌──────────────────────────────────────────────────────────────────┐
│  bot.py — run_recall_bot()                                       │
│                                                                  │
│  audio_queue (PCM bytes) ← from WS handler                      │
│          │                                                       │
│          ▼  AudioRawFrame                                        │
│      OpenAI STT (Whisper)                                        │
│          │  text                                                 │
│          ▼                                                       │
│      OpenAI LLM (GPT-4o)                                         │
│          │  text                                                 │
│          ▼                                                       │
│      Cartesia TTS  (MP3 output)                                  │
│          │  MP3 bytes                                            │
│          ▼                                                       │
│      RecallOutputProcessor                                       │
│          → RecallAudioOutputSink                                 │
│          → POST /api/v1/bot/{id}/output_audio/ (base64 MP3)      │
│          │                                                       │
│          ▼ (observer)                                            │
│  FirebaseTranscriptObserver → Firebase Realtime DB               │
└──────────────────────────────────────────────────────────────────┘
                            │
                            ▼
┌──────────────────────────────────────────────────────────────────┐
│  Web App (React)                                                 │
│  - Subscribes to Firebase `sessions/{session_id}/messages`       │
│  - Renders live transcript in sidebar panel                      │
└──────────────────────────────────────────────────────────────────┘
```

---

## Key Difference from Previous Examples

| | Examples 01–04 | Example 05 | Example 06 |
|---|---|---|---|
| Transport | `DailyTransport` | `WebsocketServerTransport` (Flutter connects to us) | `FastAPIWebsocketTransport` (Recall connects to us) |
| Audio output | via transport | via transport | REST POST to Recall's `output_audio` API |
| Serializer | built-in | `ProtobufFrameSerializer` | `RecallFrameSerializer` (custom, decodes Recall JSON events) |
| Pipeline execution | Subprocess | Subprocess | Asyncio coroutine in the FastAPI WebSocket handler |
| Meeting platform | Daily.co room | Any app via WebSocket | Zoom / Meet / Teams |

**`FastAPIWebsocketTransport`** (from `pipecat.transports.network.fastapi_websocket`) is the right Pipecat transport when you have a FastAPI WebSocket connection handed to you — it accepts the `websocket` object directly rather than binding its own server.

**`RecallFrameSerializer`** is a custom serializer that decodes Recall's JSON envelope (`audio_mixed_raw.data` event → base64 PCM buffer) into `InputAudioRawFrame` objects that STT can process. For output, it returns `None` because audio goes back to Recall via REST, not over the same WebSocket.

This pattern — `FastAPIWebsocketTransport` + custom serializer — is what the [Pipecat community uses for Recall integration](https://github.com/pipecat-ai/pipecat/issues/3272).

---

## Environment Variables

| Variable | Purpose |
|----------|---------|
| `RECALLAI_API_KEY` | Recall.ai API key — from [app.recall.ai](https://app.recall.ai) → API Keys. Header format: `Authorization: Token <key>` |
| `RECALLAI_REGION` | Recall region, e.g. `us-west-2` (default), `eu-west-2`, `ap-southeast-1` |
| `PUBLIC_WS_BASE_URL` | Publicly reachable base URL for our server, e.g. `wss://abc123.ngrok.io`. Recall must be able to connect to this. For local dev, use [ngrok](https://ngrok.com): `ngrok http 7860` |
| `OPENAI_API_KEY` | OpenAI STT + LLM |
| `CARTESIA_API_KEY` | TTS (MP3 output format) |
| `FIREBASE_SERVICE_ACCOUNT` | Firebase Admin SDK (backend writes transcript) |
| `VITE_FIREBASE_DATABASE_URL` | Firebase Realtime DB URL (frontend reads transcript) |

---

## Local Development with ngrok

Recall.ai must be able to reach your WebSocket endpoint. For local development:

```bash
# In one terminal — start the backend
uvicorn app:app --port 7860

# In another terminal — expose it publicly
ngrok http 7860
# ngrok gives you: https://abc123.ngrok.io
```

Add to `.env`:
```
PUBLIC_WS_BASE_URL=wss://abc123.ngrok.io
```

---

## API Flow

### 1. `POST /api/06/start?meeting_url=<url>`

- Calls `POST https://{region}.recall.ai/api/v1/bot/` with `recording_config.realtime_endpoints` pointing to our WS endpoint.
- Recall queues the bot to join. Returns `recall_bot_id` + `session_id`.
- Recall will connect to our `/api/06/ws/{session_id}` endpoint once the bot joins the meeting.

### 2. `GET /api/06/status/{recall_bot_id}` (polled every 3s by the web app)

- Calls `GET https://{region}.recall.ai/api/v1/bot/{id}/` to check status.
- Returns `{ status, in_call, session_id }`.
- Once `in_call: true`, the web app starts the Firebase transcript listener.

### 3. `WS /api/06/ws/{session_id}` (Recall connects here)

- FastAPI WebSocket endpoint.
- Recall sends `audio_mixed_raw.data` JSON messages with base64-encoded PCM.
- We decode PCM and push it into an `asyncio.Queue`.
- We start the Pipecat pipeline (as an asyncio task) which reads from that queue.

### 4. `POST /api/06/stop?recall_bot_id=<id>`

- Sets the `stop_event` to signal the pipeline to stop.
- Calls `POST https://{region}.recall.ai/api/v1/bot/{id}/leave_call/`.

---

## What to Try

1. Start the backend (`uvicorn app:app --port 7860`) and expose it with ngrok.
2. Set `PUBLIC_WS_BASE_URL=wss://<your-ngrok-id>.ngrok.io` in `.env`.
3. Start a Zoom or Google Meet call with at least two participants.
4. Paste the meeting URL into the web app and click "Send Bot to Meeting".
5. Wait ~10–20 seconds for the bot to join (it appears as a participant named "PipecatBot").
6. Speak in the meeting — the bot transcribes, processes, and responds with voice.
7. Watch the live transcript appear in the web app sidebar.
8. Click "Remove Bot from Meeting" to end the session.
