# Example 05 — Twilio Phone Call

A Pipecat voice + calendar bot that works over a **regular phone call** — no browser, no app. The backend places an outbound Twilio call; when the callee picks up, Twilio opens a Media Streams WebSocket to the server and Pipecat processes audio in both directions. The live transcript appears on the web dashboard via Firebase.

## Project Structure

```
pipecate-demo-examples/
├── backend/
│   ├── main.py                         # FastAPI app + Twilio routes + bot pipeline
│   ├── requirements.txt
│   └── api/
│       ├── twilio.py                   # Twilio REST helpers (make_call, hangup_call)
│       ├── google_calendar.py          # Google Calendar tool functions + tool list
│       └── firebase_observer.py        # FirebaseTranscriptObserver
├── web-app/
│   └── src/
│       ├── App.tsx                               # Composes sidebar + main (no router)
│       ├── api/backendClient.ts
│       └── components/
│           ├── PhoneBot.tsx                      # Phone number input + call status; exports PhoneTranscriptPanel
│           └── ObserversUI.tsx                   # Message type used by App.tsx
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
| `TWILIO_ACCOUNT_SID` | [Twilio Console](https://console.twilio.com) → Account Info |
| `TWILIO_AUTH_TOKEN` | Twilio Console → Account Info |
| `TWILIO_PHONE_NUMBER` | Twilio Console → Phone Numbers → your number (E.164) |
| `PUBLIC_BASE_URL` | Publicly reachable HTTPS URL for your server (e.g. ngrok) |
| `PUBLIC_WS_BASE_URL` | Publicly reachable WSS URL for your server |
| `GOOGLE_CALENDAR_CREDENTIALS` | Google Cloud Console → Service Account JSON (single-line) |
| `GOOGLE_CALENDAR_ID` | `primary` or your shared calendar ID |
| `FIREBASE_SERVICE_ACCOUNT` | Firebase Console → Service Account JSON (single-line) |
| `VITE_FIREBASE_DATABASE_URL` | Firebase Console → Realtime Database URL |

#### Public URL requirement

Twilio must be able to reach your server over the internet to deliver TwiML webhooks and open the Media Streams WebSocket. Use [ngrok](https://ngrok.com) or a similar tunnel during development:

```bash
ngrok http 7860
# Copy the https URL → PUBLIC_BASE_URL
# Copy the wss URL  → PUBLIC_WS_BASE_URL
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

Open http://localhost:5173, enter a phone number (E.164 format, e.g. `+15551234567`), and click **Call**.

---

## How it works

1. Enter a phone number and click **Call** — backend calls Twilio REST API to place an outbound call
2. Your phone rings — pick up to connect
3. Twilio fetches TwiML from `/api/phone-bot/twiml` and opens a Media Streams WebSocket to `/api/phone-bot/ws/{session_id}`
4. Pipecat bot runs the pipeline: mulaw audio in → STT → LLM (+calendar tools) → TTS → mulaw audio out
5. Live transcript appears in the web dashboard via Firebase
6. Click **Hang Up** to end the call

---

## Walkthrough

### The big picture

```
┌─────────────────────────────────────────────────────────────────────┐
│  Browser (React)                                                    │
│  PhoneBot.tsx  ──POST /api/phone-bot/call?to=+15551234567──►        │
└─────────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────────┐
│  FastAPI  (main.py)                                                 │
│  1. make_call(to, from, twiml_url)  → Twilio REST API              │
│  2. returns { session_id, call_sid }  ──────────────────────────► │
└─────────────────────────────────────────────────────────────────────┘
                                │
                                ▼  Twilio places outbound call
┌─────────────────────────────────────────────────────────────────────┐
│  Callee phone rings — picks up                                      │
└─────────────────────────────────────────────────────────────────────┘
                                │
                                ▼  Twilio fetches TwiML
┌─────────────────────────────────────────────────────────────────────┐
│  FastAPI  GET/POST /api/phone-bot/twiml?session_id=...              │
│  Returns: <Connect><Stream url="wss://.../ws/{session_id}"/></Connect>│
└─────────────────────────────────────────────────────────────────────┘
                                │
                                ▼  Twilio opens Media Streams WebSocket
┌─────────────────────────────────────────────────────────────────────┐
│  FastAPI  WS /api/phone-bot/ws/{session_id}                         │
│  1. wait for "start" event → extract stream_sid                     │
│  2. asyncio.create_task(run_phone_bot(websocket, session_id, ...))  │
│                                                                     │
│  Bot pipeline:                                                      │
│  FastAPIWebsocketTransport.input()                                  │
│       │  mulaw JSON  →  TwilioFrameSerializer.deserialize()         │
│       │  InputAudioRawFrame (PCM)                                   │
│       ▼                                                             │
│  SileroVAD → STT → LLM (+tools) → TTS                              │
│       │  AudioRawFrame (PCM)                                        │
│       ▼  TwilioFrameSerializer.serialize()                          │
│  FastAPIWebsocketTransport.output()                                 │
│       │  mulaw JSON → Twilio → callee speaker                       │
│                                                                     │
│  FirebaseTranscriptObserver → Firebase → web dashboard              │
└─────────────────────────────────────────────────────────────────────┘
```

---

### Session lifecycle

```
Browser             FastAPI             Twilio                  Callee phone
   │                   │                  │                          │
   │── POST /call ─────►                  │                          │
   │   to=+15551234567  │                  │                          │
   │                   │── REST: create call ──────────────────────► │
   │                   │   url=twiml_url   │                         │ (phone rings)
   │◄── { session_id,  │                  │                          │
   │      call_sid } ──│                  │                          │
   │                   │                  │                          │ (picks up)
   │  subscribe Firebase                  │◄── GET /twiml ───────────│
   │                   │── TwiML ─────────►                          │
   │                   │  <Stream url=wss/ws/{id}>                   │
   │                   │                  │── WS connect ────────────►
   │                   │  read "start" event → stream_sid            │
   │                   │  run_phone_bot(ws, session_id, stream_sid, call_sid)
   │                   │                  │                          │
   │  [conversation — mulaw frames via WebSocket ↔ Twilio ↔ phone]  │
   │                   │                  │                          │
   │── POST /stop ─────►                  │                          │
   │   session_id=...  │  task.cancel()   │                          │
   │                   │── hangup_call() ─►                          │
   │◄── { stopped } ───│                  │                          │
```

---

### The Pipecat pipeline

```
FastAPIWebsocketTransport.input()   ← Twilio Media Streams WebSocket
      │
      │  JSON: { event: "media", media: { payload: "<base64 mulaw>" } }
      │
      ▼  TwilioFrameSerializer.deserialize()
      │  InputAudioRawFrame  (mulaw → PCM, 8 kHz)
      ▼
[SileroVAD]  (stop_secs=0.8)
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
                                      │  AudioRawFrame (PCM)
                                      ▼
                    TwilioFrameSerializer.serialize()
                                      │  JSON: mulaw payload
                                      ▼
                    FastAPIWebsocketTransport.output()
                                      │  → Twilio → callee speaker
```

```python
serializer = TwilioFrameSerializer(
    stream_sid=stream_sid,
    call_sid=call_sid,
    account_sid=os.environ["TWILIO_ACCOUNT_SID"],
    auth_token=os.environ["TWILIO_AUTH_TOKEN"],
)

transport = FastAPIWebsocketTransport(
    websocket=websocket,
    params=FastAPIWebsocketParams(
        audio_in_enabled=True,
        audio_out_enabled=True,
        add_wav_header=False,   # Twilio wants raw mulaw, not WAV
        vad_enabled=True,
        vad_analyzer=SileroVADAnalyzer(params=VADParams(stop_secs=0.8)),
        serializer=serializer,
    ),
)
```

`TwilioFrameSerializer` handles the mulaw ↔ PCM conversion and knows how to hang up the call via the Twilio REST API (using `call_sid`) when the pipeline ends.

---

### Key components

#### Transport — `FastAPIWebsocketTransport`

```
Twilio Media Streams WebSocket
      │  JSON events: "connected", "start", "media", "stop"
      ▼
FastAPIWebsocketTransport  (wraps a FastAPI WebSocket object)
      ├── input()   → deserializes media events → InputAudioRawFrame
      └── output()  ← serializes AudioRawFrame → mulaw JSON → Twilio
```

Unlike `WebsocketServerTransport` (Example 04) which *listens* for connections, `FastAPIWebsocketTransport` *accepts* a connection that FastAPI has already upgraded — the WebSocket is passed in as a constructor argument.

---

#### Twilio serializer — `TwilioFrameSerializer`

```
Incoming (deserialize):
  JSON { event: "media", media: { payload: "<base64 mulaw 8kHz>" } }
      │
      ▼
  base64.decode  →  mulaw bytes
      │
      ▼
  audioop.ulaw2lin()  →  PCM 16-bit
      │
      ▼
  InputAudioRawFrame(audio=pcm, sample_rate=8000, num_channels=1)

Outgoing (serialize):
  AudioRawFrame(audio=pcm)
      │
      ▼
  audioop.lin2ulaw()  →  mulaw bytes
      │
      ▼
  base64.encode  →  JSON { event: "media", streamSid, media: { payload } }
```

Twilio Media Streams sends and expects 8 kHz mulaw audio as JSON-wrapped base64. The serializer handles all encoding/decoding transparently.

---

#### TwiML webhook

```
POST /api/phone-bot/twiml?session_id={id}
      │
      ▼
<?xml version="1.0"?>
<Response>
  <Connect>
    <Stream url="wss://your-public-host/api/phone-bot/ws/{session_id}" />
  </Connect>
</Response>
```

Twilio fetches this URL when the callee picks up. The `<Stream>` instruction opens a WebSocket to our `/ws/{session_id}` endpoint and starts streaming audio both ways.

---

#### Twilio REST helper (`backend/api/twilio.py`)

```
make_call(to, from_number, twiml_url)
      │
      ▼
POST https://api.twilio.com/2010-04-01/Accounts/{SID}/Calls.json
      { To, From, Url: twiml_url }
      │
      ▼
{ sid: "CA...", status: "queued", ... }

hangup_call(call_sid)
      │
      ▼
POST .../Calls/{call_sid}.json  { Status: "completed" }
```

```python
async def make_call(to: str, from_number: str, twiml_url: str) -> dict:
    async with aiohttp.ClientSession() as http:
        async with http.post(
            _calls_url(),
            data={"To": to, "From": from_number, "Url": twiml_url},
            auth=aiohttp.BasicAuth(_account_sid(), _auth_token()),
        ) as resp:
            body = await resp.json()
            if resp.status not in (200, 201):
                raise RuntimeError(body)
            return body
```

---

### Event handlers

```
WebSocket event                     Action
─────────────────────────────────   ──────────────────────────────────────────────────
on_client_connected            →    queue phone greeting LLMMessagesFrame
                                    bot greets caller warmly

on_client_disconnected         →    session_ref.child("status").set("ended")
                                    task.cancel()
```

```python
@transport.event_handler("on_client_connected")
async def on_client_connected(transport, websocket):
    messages.append({"role": "user", "content": "The phone call just connected. Please greet the caller warmly and ask how you can help."})
    await task.queue_frames([LLMMessagesFrame(messages)])

@transport.event_handler("on_client_disconnected")
async def on_client_disconnected(transport, websocket):
    session_ref.child("status").set("ended")
    await task.cancel()
```

---

### FastAPI server

```
POST /api/phone-bot/call?to=+15551234567
      │
      ├── session_id = uuid4().hex
      ├── twiml_url = PUBLIC_BASE_URL + /api/phone-bot/twiml?session_id=...
      ├── make_call(to, TWILIO_PHONE_NUMBER, twiml_url)  → call_sid
      ├── _phone_sessions[session_id] = { call_sid, pipeline_task: None }
      └── return { session_id, call_sid }

GET/POST /api/phone-bot/twiml?session_id=...
      └── return TwiML XML with <Stream url=wss/.../ws/{session_id}>

WS /api/phone-bot/ws/{session_id}
      │
      ├── accept WebSocket
      ├── read messages until { event: "start" } → stream_sid
      └── asyncio.create_task(run_phone_bot(ws, session_id, stream_sid, call_sid))

POST /api/phone-bot/stop?session_id=...
      │
      ├── pipeline_task.cancel()
      └── hangup_call(call_sid)
```

```python
@app.post("/api/phone-bot/call")
async def call(to: str):
    session_id = uuid.uuid4().hex
    twiml_url = f"{_public_http_base()}/api/phone-bot/twiml?session_id={session_id}"
    result = await make_call(to, from_number, twiml_url)
    _phone_sessions[session_id] = {"call_sid": result["sid"], "pipeline_task": None}
    return JSONResponse({"session_id": session_id, "call_sid": result["sid"]})

@app.websocket("/api/phone-bot/ws/{session_id}")
async def phone_ws(websocket: WebSocket, session_id: str):
    await websocket.accept()
    # Read until "start" event to get stream_sid
    async for raw in websocket.iter_text():
        msg = json.loads(raw)
        if msg.get("event") == "start":
            stream_sid = msg["start"]["streamSid"]
            break
    task = asyncio.create_task(run_phone_bot(websocket, session_id, stream_sid, call_sid))
```

The `stream_sid` must be read from Twilio's `"start"` message before the pipeline starts — `TwilioFrameSerializer` needs it to construct outgoing audio events.

---

### React frontend

```
App.tsx
  ├── <PhoneTranscriptPanel messages={messages} />   ← left sidebar
  └── <main>
        <PhoneBot onMessages={setMessages} />         ← right panel
      </main>
```

`App.tsx` owns the `messages` state array (typed as `Message[]` from `ObserversUI.tsx`). `PhoneBot` calls `onMessages` as the Firebase transcript updates; `PhoneTranscriptPanel` renders the sidebar. No React Router; there is only one page.

```
PhoneBot.tsx  state machine
      │
      ├── idle     →  phone number input + "Call" button
      ├── calling  →  "Placing call…" status
      ├── active   →  green pulse + session/call SID info + "Hang Up" button
      │               Firebase subscription active → transcript panel
      └── error    →  error message + retry
```

```ts
// backendClient.ts
startPhoneCall(to: string)      // POST /api/phone-bot/call?to=...  → { session_id, call_sid }
stopPhoneCall(session_id)       // POST /api/phone-bot/stop?session_id=...
```

The web UI never embeds an iframe — the audio is on the phone. The browser's job is only to initiate the call, display status, and show the Firebase transcript.

---

### What's different from Example 04

| | Example 04 | Example 05 |
|---|---|---|
| Transport | `WebsocketServerTransport` (bot listens) | `FastAPIWebsocketTransport` (Twilio connects to us) |
| Audio client | Flutter app via Protobuf | Callee's phone via Twilio mulaw |
| Serializer | `ProtobufFrameSerializer` | `TwilioFrameSerializer` (mulaw ↔ PCM) |
| Session start | App startup / `/reset` | `POST /call` → Twilio places outbound call |
| TwiML webhook | None | `GET/POST /twiml` — returns `<Connect><Stream>` |
| WebSocket initiator | Flutter app connects to us | Twilio connects to us |
| New env vars | `WS_BOT_HOST` | `TWILIO_*`, `PUBLIC_BASE_URL`, `PUBLIC_WS_BASE_URL` |
| No Daily room | No | No `DAILY_API_KEY` needed |

---

### Key files

| File | Purpose |
|------|---------|
| `backend/main.py` | FastAPI server — `/call`, `/twiml`, `/ws/{id}`, `/stop` routes + bot pipeline |
| `backend/api/twilio.py` | `make_call`, `hangup_call` Twilio REST helpers |
| `backend/api/firebase_observer.py` | `FirebaseTranscriptObserver` + Firebase init helpers |
| `backend/api/google_calendar.py` | Calendar tool functions and `CALENDAR_TOOLS` schema |
| `web-app/src/App.tsx` | Root layout — composes `PhoneTranscriptPanel` sidebar + `PhoneBot` main panel |
| `web-app/src/components/PhoneBot.tsx` | Phone number input, call status state machine; exports `PhoneTranscriptPanel` |
| `web-app/src/components/ObserversUI.tsx` | `Message` type shared with `App.tsx` |
| `web-app/src/api/backendClient.ts` | `startPhoneCall` / `stopPhoneCall` HTTP calls |
| `.env.example` | Template for all required env vars |
