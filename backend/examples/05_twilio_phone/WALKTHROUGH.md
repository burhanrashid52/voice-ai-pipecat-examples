# Example 05 — Twilio Phone Call: End-to-End Walkthrough

> **Video:** [24:22 — Example 5: Real Phone Calls — Twilio](https://www.youtube.com/watch?v=9lKkAXTh2vs&t=1462s)

This example shows how Pipecat works over PSTN — a regular phone call, no app required. The transport changes from Daily.co WebRTC to Twilio Media Streams over WebSocket. The pipeline, tool chain, and Firebase observer are identical to Example 03.

---

## Prerequisites

Requires all keys from Examples 01–04, plus three new Twilio items:

| Variable | How to get it |
|---|---|
| `TWILIO_ACCOUNT_SID` | [Twilio Console](https://console.twilio.com) → Account Info |
| `TWILIO_AUTH_TOKEN` | Twilio Console → Account Info |
| `TWILIO_PHONE_NUMBER` | Twilio Console → Phone Numbers → Buy a number |
| `PUBLIC_WS_BASE_URL` | Your publicly reachable server URL (e.g. `https://abc123.ngrok-free.app` for local dev via ngrok). Used to build the TwiML webhook URL and the Media Streams WebSocket URL. |

Twilio must be able to reach your server over the public internet. For local development, use [ngrok](https://ngrok.com): `ngrok http 7860`.

---

## Architecture

```
Web UI (React)
    │  POST /api/phone-bot/call  (to: "+15551234567")
    ▼
FastAPI (router.py)
    │  Calls Twilio REST API → Creates outbound call
    │  Passes twiml_url = https://your-server/api/phone-bot/twiml?session_id=...
    │  Returns { session_id, call_sid }
    ▼
Twilio PSTN
    │  Dials the number. Callee picks up.
    │  Twilio fetches twiml_url → receives TwiML
    │
    │  TwiML instructs Twilio to open a Media Stream WebSocket to:
    │  wss://your-server/api/phone-bot/ws/{session_id}
    ▼
FastAPI WebSocket  /api/phone-bot/ws/{session_id}
    │  Accepts Twilio Media Streams connection
    │  Reads first "start" message → extracts stream_sid
    │  Spawns run_phone_bot() as an asyncio task
    ▼
bot.py (Pipecat pipeline)
    │
    │  FastAPIWebsocketTransport (with TwilioFrameSerializer)
    │       │  mulaw audio frames IN  (from Twilio)
    │       │  mulaw audio frames OUT (to Twilio)
    │
    │  SileroVAD detects end of speech
    │       │
    │  OpenAISTTService (Whisper)  → TranscriptionFrame
    │       │
    │  context_aggregator.user()
    │       │
    │  OpenAILLMService (GPT-4o)  → may call calendar tools
    │       │
    │  CartesiaTTSService          → AudioRawFrame
    │       │
    │  FastAPIWebsocketTransport.output()
    │       │  audio serialised back to mulaw JSON → Twilio → callee speaker
    │
    │  FirebaseTranscriptObserver → Firebase Realtime DB → web dashboard
    ▼
Callee hears the bot's response over the phone
```

---

## How Twilio Media Streams Works

When Twilio dials a number and the callee picks up, Twilio opens a WebSocket connection to your server and begins streaming audio as JSON events:

```json
{ "event": "media", "media": { "payload": "<base64 mulaw>", "track": "inbound" } }
```

Twilio uses **mulaw (μ-law) encoding at 8 kHz** — the standard PSTN codec. Pipecat's `TwilioFrameSerializer` handles decoding mulaw → PCM on input, and encoding PCM → mulaw on output, so the rest of the pipeline sees normal `AudioRawFrame` objects and doesn't need to know it's a phone call.

### Event sequence

1. `connected` — WebSocket handshake complete
2. `start` — stream begins; contains `streamSid` and `callSid`
3. `media` — continuous audio chunks (one per ~20 ms)
4. `stop` — caller hung up

The `streamSid` is required by `TwilioFrameSerializer` to address outbound audio back to the right stream. The router reads it from the `start` event before handing the socket to the bot.

---

## Key Code: `router.py`

### POST /api/phone-bot/call — Initiate the call

```python
session_id = uuid.uuid4().hex
twiml_url = f"{_public_http_base()}/api/phone-bot/twiml?session_id={session_id}"

payload = { "To": to, "From": from_number, "Url": twiml_url }
# POST to Twilio REST API → Twilio dials `to`
```

`_public_http_base()` converts a `wss://` or `ws://` URL to `https://`/`http://` — Twilio's `Url` parameter must be HTTP(S), not WebSocket.

### POST/GET /api/phone-bot/twiml — TwiML webhook

```python
ws_url = f"{_public_ws_base()}/api/phone-bot/ws/{session_id}"

xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<Response>
  <Connect>
    <Stream url="{ws_url}" />
  </Connect>
</Response>"""
```

Twilio fetches this endpoint once the call connects. The TwiML tells Twilio to open a Media Stream WebSocket to `ws_url`. `_public_ws_base()` ensures the scheme is `wss://` or `ws://`.

### WS /api/phone-bot/ws/{session_id} — Media Streams endpoint

```python
async for raw in websocket.iter_text():
    msg = json.loads(raw)
    if msg.get("event") == "start":
        stream_sid = msg["start"]["streamSid"]
        break

task = asyncio.create_task(
    run_phone_bot(websocket, session_id, stream_sid, call_sid)
)
```

The router reads the `start` event to extract `stream_sid`, then hands the live WebSocket to the bot pipeline.

---

## Key Code: `bot.py`

### Transport — `FastAPIWebsocketTransport` + `TwilioFrameSerializer`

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
        add_wav_header=False,    # Twilio wants raw mulaw, not WAV
        vad_enabled=True,
        vad_analyzer=SileroVADAnalyzer(...),
        serializer=serializer,
    ),
)
```

`TwilioFrameSerializer` does two things:
- **`deserialize`** — converts the incoming Twilio `media` JSON event into an `InputAudioRawFrame` (PCM)
- **`serialize`** — converts an outgoing `AudioRawFrame` (PCM) into a Twilio `media` JSON event (mulaw)

The `call_sid` + Twilio credentials are used by the serializer to hang up the call when the pipeline ends.

### Pipeline

```python
pipeline = Pipeline([
    transport.input(),              # Receive mulaw audio from Twilio, decode to PCM
    stt,                            # Whisper: PCM → text
    context_aggregator.user(),      # Add user message to context
    llm,                            # GPT-4o — may call calendar tools
    tts,                            # Cartesia: text → PCM
    transport.output(),             # Encode PCM → mulaw, send back to Twilio
    context_aggregator.assistant(), # Save assistant reply to context
])
```

The pipeline is identical to Example 03. Only `transport` changed.

### Calendar tools

The bot has the same Google Calendar tools as Examples 02–03:

```python
llm.register_function("get_upcoming_events", get_upcoming_events)
llm.register_function("create_event", create_event)

context = OpenAILLMContext(messages, CALENDAR_TOOLS)
```

The caller can ask "What's on my calendar today?" or "Schedule a meeting at 3pm" over the phone.

### Greeting — `on_client_connected`

```python
@transport.event_handler("on_client_connected")
async def on_client_connected(transport, websocket):
    messages.append({
        "role": "user",
        "content": "The phone call just connected. Please greet the caller warmly and ask how you can help.",
    })
    await task.queue_frames([LLMMessagesFrame(messages)])
```

Because there's no "first participant joined" event like in Daily.co, we trigger the greeting from `on_client_connected` — fired as soon as the Twilio WebSocket connects.

### Firebase transcript observer

```python
observer = FirebaseTranscriptObserver(session_ref)
task = PipelineTask(pipeline, params=PipelineParams(allow_interruptions=True), observers=[observer])
```

Unchanged from Example 03 — the web dashboard shows the live phone call transcript.

---

## Data Flow (Step by Step)

1. Frontend POSTs to `/api/phone-bot/call` with a phone number.
2. Router calls Twilio REST API → Twilio dials the number.
3. Callee picks up → Twilio fetches `/api/phone-bot/twiml?session_id=...`.
4. TwiML tells Twilio to open a Media Streams WebSocket to `/api/phone-bot/ws/{session_id}`.
5. Twilio connects; router reads `stream_sid` from the `start` event.
6. Router spawns `run_phone_bot(websocket, session_id, stream_sid, call_sid)`.
7. Bot greets the caller via `on_client_connected`.
8. Caller speaks → mulaw audio events → `TwilioFrameSerializer.deserialize()` → `InputAudioRawFrame` (PCM).
9. SileroVAD detects end of utterance → STT → `TranscriptionFrame`.
10. `FirebaseTranscriptObserver` writes `{role: "user", text: "..."}` to Firebase.
11. LLM generates reply (may call calendar tools) → TTS → `AudioRawFrame` (PCM).
12. `TwilioFrameSerializer.serialize()` → mulaw JSON → Twilio WebSocket → callee's speaker.
13. `FirebaseTranscriptObserver` writes `{role: "assistant", text: "..."}` to Firebase.
14. Web dashboard transcript updates in real time via Firebase `onValue` listener.

---

## What's Different from Example 04

| | Example 04 | Example 05 |
|---|---|---|
| Transport | `DailyTransport` (WebRTC) | `FastAPIWebsocketTransport` + `TwilioFrameSerializer` |
| Audio encoding | Opus/PCM (Daily handles it) | mulaw 8 kHz (Twilio PSTN codec) |
| Session start | User joins Daily room in browser | Caller dials a phone number |
| Greeting trigger | `on_first_participant_joined` | `on_client_connected` |
| Pipeline | Unchanged | Unchanged |
| Calendar tools | ✓ | ✓ |
| Firebase observer | ✓ | ✓ |
| New env vars | — | `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_PHONE_NUMBER`, `PUBLIC_WS_BASE_URL` |

---

## Key Files

| File | Purpose |
|------|---------|
| [`backend/examples/04_twilio_phone/bot.py`](bot.py) | Pipecat pipeline — `FastAPIWebsocketTransport`, `TwilioFrameSerializer`, calendar tools, Firebase observer |
| [`backend/examples/04_twilio_phone/router.py`](router.py) | FastAPI routes — `/call`, `/twiml`, `/ws/{session_id}`, `/stop` |
| [`backend/observers/firebase_observer.py`](../../observers/firebase_observer.py) | Shared `FirebaseTranscriptObserver` (unchanged from Example 03) |
| [`backend/tools/google_calendar.py`](../../tools/google_calendar.py) | Shared calendar tool functions (unchanged from Example 02) |
| [`web-app/src/components/PhoneBot.tsx`](../../../web-app/src/components/PhoneBot.tsx) | React UI — phone number input, call controls, Firebase transcript panel |
| [`.env.example`](../../../.env.example) | Template including Twilio and `PUBLIC_WS_BASE_URL` |
