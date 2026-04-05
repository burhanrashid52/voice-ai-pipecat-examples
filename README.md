# Example 01 — Basic Daily.co Bot

A minimal Pipecat voice bot using Daily.co for transport, OpenAI Whisper for STT, GPT-4o for LLM, and Cartesia for TTS.

## Project Structure

```
pipecate-demo-examples/
├── backend/
│   ├── main.py             # FastAPI app + route + bot pipeline
│   ├── requirements.txt
│   └── api/
│       └── daily.py        # Daily.co API helper
├── web-app/
│   └── src/
│       ├── App.tsx
│       ├── api/backendClient.ts
│       └── components/DailyRoom.tsx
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
| `DAILY_API_KEY` | [Daily Dashboard](https://dashboard.daily.co) → Developers → API Keys |
| `OPENAI_API_KEY` | [OpenAI Platform](https://platform.openai.com/api-keys) |
| `CARTESIA_API_KEY` | [Cartesia Dashboard](https://play.cartesia.ai) → API Keys |
| `CARTESIA_VOICE_ID` | Cartesia Dashboard → Voices → pick a voice → copy ID |

### 2. Backend

```bash
cd backend
python3.12 -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --port 7860 --reload
```

### 3. Web app

```bash
cd web-app
npm install
npm run dev
```

Open http://localhost:5173

## How it works

1. Click **Start Bot** — backend creates a Daily room and spawns the bot pipeline
2. Daily iframe loads — click "Join" and allow microphone access
3. Talk to the bot: Whisper STT → GPT-4o → Cartesia TTS
4. Click **Stop Bot** to end the session

---

## Walkthrough

### The big picture

```
Browser (React)
    │  POST /api/daily-bot/start
    ▼
FastAPI (main.py)
    │  Creates a Daily room, mints bot + user tokens
    │  Spawns bot pipeline as an asyncio task
    │  Returns { room_url, token } to the browser
    ▼
Browser
    │  Embeds Daily room in an <iframe>
    │  User clicks "Join" and speaks
    ▼
Bot pipeline (main.py)
    │  DailyTransport receives audio
    │  SileroVAD detects end of speech
    │  OpenAISTTService (Whisper) → transcription
    │  OpenAILLMService (GPT-4o) → text reply
    │  CartesiaTTSService → audio
    │  DailyTransport sends audio back into the room
    ▼
Browser (user hears the response)
```

---

### The Pipecat pipeline

The entire voice loop is declared in `backend/main.py` as a `Pipeline`:

```python
Pipeline([
    transport.input(),              # 1. Receive audio from Daily
    stt,                            # 2. Transcribe speech → text (OpenAI Whisper)
    context_aggregator.user(),      # 3. Add user message to conversation context
    llm,                            # 4. Generate reply (GPT-4o)
    tts,                            # 5. Convert reply → audio (Cartesia)
    transport.output(),             # 6. Send audio back to Daily
    context_aggregator.assistant(), # 7. Save assistant reply to context
])
```

Pipecat processes frames through these stages in order. Audio comes in as `AudioRawFrame`, Silero VAD (configured on the transport) detects speech boundaries, and the pipeline only runs the downstream stages once a full utterance is detected.

---

### Key components

#### Transport — `DailyTransport`

Handles all WebRTC I/O through Daily.co. Configured with VAD so the pipeline triggers only at natural speech boundaries:

```python
transport = DailyTransport(
    room_url, token, "DemoBot",
    DailyParams(
        audio_in_enabled=True,
        audio_out_enabled=True,
        vad_enabled=True,
        vad_analyzer=SileroVADAnalyzer(params=VADParams(stop_secs=0.8)),
    ),
)
```

`stop_secs=0.8` means the VAD waits 0.8 seconds of silence before treating the utterance as complete and passing it downstream.

#### STT — `OpenAISTTService`

Sends the accumulated audio to OpenAI Whisper and returns a `TranscriptionFrame` with the text:

```python
stt = OpenAISTTService(api_key=os.environ["OPENAI_API_KEY"])
```

#### LLM — `OpenAILLMService`

Takes the conversation context (system prompt + history) and generates a reply. `create_context_aggregator` creates a matched pair that saves user turns before the LLM and assistant turns after:

```python
llm = OpenAILLMService(api_key=os.environ["OPENAI_API_KEY"], model="gpt-4o")
context = OpenAILLMContext(messages)
context_aggregator = llm.create_context_aggregator(context)
```

#### TTS — `CartesiaTTSService`

Converts the LLM's text reply to audio. The `voice_id` selects the voice; the default is "Barbershop Man":

```python
tts = CartesiaTTSService(
    api_key=os.environ["CARTESIA_API_KEY"],
    voice_id=os.environ.get("CARTESIA_VOICE_ID", "79a125e8-cd45-4c13-8a67-188112f4dd22"),
)
```

---

### Event handlers

Two transport events drive the session lifecycle:

```python
@transport.event_handler("on_first_participant_joined")
async def on_first_participant_joined(transport, participant):
    await transport.capture_participant_transcription(participant["id"])
    messages.append({"role": "user", "content": "Please greet the user warmly."})
    await task.queue_frames([LLMMessagesFrame(messages)])
```

When the first human joins, this injects a prompt that triggers the bot to speak first. `capture_participant_transcription` enables Whisper-based transcription for that participant.

```python
@transport.event_handler("on_participant_left")
async def on_participant_left(transport, participant, reason):
    await task.cancel()
```

When the user leaves, the pipeline task is cancelled and the bot shuts down cleanly.

---

### FastAPI server

`main.py` also contains the FastAPI app and two routes:

```python
@app.post("/api/daily-bot/start")
async def start():
    room_url, bot_token, user_token = await create_room_with_tokens(_daily_helper)
    _bot_procs[room_url] = asyncio.create_task(run_bot(room_url, bot_token))
    return JSONResponse({"room_url": room_url, "token": user_token})

@app.post("/api/daily-bot/stop")
async def stop(room_url: str):
    task = _bot_procs.pop(room_url, None)
    if task:
        task.cancel()
    await delete_room(_daily_helper, room_url)
    return JSONResponse({"stopped": True})
```

`run_bot` runs as an asyncio task so the HTTP response returns immediately while the bot pipeline runs concurrently. The `DailyRESTHelper` is initialised once at startup via FastAPI's lifespan and shared across requests.

---

### Daily.co room helper (`backend/api/daily.py`)

Creates a short-lived room with separate bot and user tokens:

```python
async def create_room_with_tokens(daily_helper, expiry_seconds=600):
    expiry = int(time.time()) + expiry_seconds
    room = await daily_helper.create_room(
        DailyRoomParams(properties=DailyRoomProperties(exp=expiry, enable_chat=False))
    )
    bot_token = await daily_helper.get_token(room.url, expiry_time=expiry_seconds, owner=True)
    user_token = await daily_helper.get_token(room.url, expiry_time=expiry_seconds, owner=False)
    return room.url, bot_token, user_token
```

The bot token has `owner=True` (needed to record/transcribe); the user token is passed to the browser and embedded in the iframe URL.

---

### React frontend

`App.tsx` renders `<DailyRoom />` directly — no router:

```tsx
import DailyRoom from "./components/DailyRoom";

export default function App() {
  return <DailyRoom />;
}
```

`DailyRoom.tsx` manages a simple state machine (`idle → loading → active → error`) and embeds the Daily room in an iframe once the session starts:

```tsx
<iframe
  src={`${session.room_url}?t=${session.token}`}
  allow="microphone; camera; display-capture"
  className="w-full h-[600px] rounded-xl border border-gray-700"
/>
```

The `?t=token` query param is how Daily.co authenticates the iframe user without a separate join flow.

---

### Key files

| File | Purpose |
|------|---------|
| `backend/main.py` | FastAPI server — `/api/daily-bot/start` and `/api/daily-bot/stop` routes + bot pipeline |
| `backend/api/daily.py` | Daily.co room/token creation and room deletion helpers |
| `web-app/src/api/backendClient.ts` | `startDailyBot` / `stopDailyBot` HTTP calls |
| `web-app/src/components/DailyRoom.tsx` | React UI — Start/Stop controls and Daily iframe |
| `.env.example` | Template for all required env vars |
