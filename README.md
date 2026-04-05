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
┌─────────────────────────────────────────────────────────┐
│  Browser (React)                                        │
│  DailyRoom.tsx  ──POST /api/daily-bot/start──►          │
└─────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────┐
│  FastAPI  (main.py)                                     │
│  1. create_room_with_tokens()  → room_url, tokens       │
│  2. asyncio.create_task(run_bot(...))                   │
│  3. return { room_url, token }  ──────────────────────► │
└─────────────────────────────────────────────────────────┘
                                │
                    ┌───────────┘
                    │  Browser embeds Daily <iframe>
                    │  User joins and speaks
                    ▼
┌─────────────────────────────────────────────────────────┐
│  Bot pipeline  (run_bot in main.py)                     │
│                                                         │
│  DailyTransport.input()                                 │
│       │  AudioRawFrame (raw PCM)                        │
│       ▼                                                 │
│  SileroVAD  (stop_secs=0.8)                             │
│       │  VADEvent → flushes accumulated audio           │
│       ▼                                                 │
│  OpenAISTTService  (Whisper)                            │
│       │  TranscriptionFrame                             │
│       ▼                                                 │
│  context_aggregator.user()                              │
│       │  appends user turn to context                   │
│       ▼                                                 │
│  OpenAILLMService  (GPT-4o)                             │
│       │  TextFrame chunks (streamed)                    │
│       ▼                                                 │
│  CartesiaTTSService                                     │
│       │  AudioRawFrame chunks (streamed)                │
│       ▼                                                 │
│  DailyTransport.output()                                │
│       │  plays audio back in the room                   │
│       ▼                                                 │
│  context_aggregator.assistant()                         │
│       │  appends assistant turn to context              │
└─────────────────────────────────────────────────────────┘
                                │
                                ▼
                    Browser (user hears the reply)
```

---

### Session lifecycle

```
Browser                     FastAPI                     Daily API
   │                           │                            │
   │── POST /start ───────────►│                            │
   │                           │── create_room() ──────────►│
   │                           │◄── room_url ───────────────│
   │                           │── get_token(owner=True) ──►│  bot token
   │                           │── get_token(owner=False) ─►│  user token
   │                           │◄── tokens ─────────────────│
   │                           │                            │
   │                           │  asyncio.create_task(run_bot)
   │                           │  [bot joins room via WebRTC]
   │                           │                            │
   │◄── { room_url, token } ───│                            │
   │                           │                            │
   │  embed iframe ─────────────────────────────────────────►│
   │  user joins room                                        │
   │                                                         │
   │  [conversation runs until user leaves or Stop pressed]  │
   │                                                         │
   │── POST /stop ────────────►│                            │
   │                           │  task.cancel()             │
   │                           │── delete_room() ──────────►│
   │◄── { stopped: true } ─────│                            │
```

The bot token has `owner=True` (required for transcription). The user token is non-owner and gets passed to the browser for the iframe.

---

### The Pipecat pipeline

```
transport.input()          ← WebRTC audio in from Daily
      │
      │  AudioRawFrame  (16 kHz PCM)
      ▼
[SileroVAD inside transport]
      │
      │  fires when 0.8s silence detected → accumulated audio released
      ▼
OpenAISTTService           ← sends audio to Whisper API
      │
      │  TranscriptionFrame  ("what's the weather?")
      ▼
context_aggregator.user()  ← appends { role: "user", content: "..." }
      │
      ▼
OpenAILLMService           ← streams GPT-4o response
      │
      │  TextFrame chunks
      ▼
CartesiaTTSService         ← converts text chunks to audio
      │
      │  AudioRawFrame chunks
      ▼
transport.output()         ← sends audio back into Daily room
      │
      ▼
context_aggregator.assistant()  ← appends { role: "assistant", content: "..." }
```

```python
pipeline = Pipeline([
    transport.input(),              # 1. Receive audio from Daily
    stt,                            # 2. Transcribe speech → text (OpenAI Whisper)
    context_aggregator.user(),      # 3. Add user message to conversation context
    llm,                            # 4. Generate reply (GPT-4o)
    tts,                            # 5. Convert reply → audio (Cartesia)
    transport.output(),             # 6. Send audio back to Daily
    context_aggregator.assistant(), # 7. Save assistant reply to context
])

task = PipelineTask(pipeline, params=PipelineParams(allow_interruptions=True))
runner = PipelineRunner()
await runner.run(task)
```

`allow_interruptions=True` means the bot stops speaking immediately if the user starts talking.

---

### Key components

#### Transport — `DailyTransport`

```
Daily.co room (WebRTC)
      │  raw audio stream
      ▼
DailyTransport
      ├── input()   →  feeds AudioRawFrames into the pipeline
      ├── SileroVAD →  gates the pipeline at speech boundaries
      └── output()  ←  receives AudioRawFrames from TTS and plays them
```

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

`stop_secs=0.8` — the VAD waits 0.8 s of silence before treating the utterance as complete and releasing audio downstream. Lower values feel more responsive; higher values avoid cutting off slow speakers.

---

#### STT — `OpenAISTTService`

```
AudioRawFrame (accumulated utterance)
      │
      ▼
OpenAI Whisper API
      │
      ▼
TranscriptionFrame  ("hello, how are you?")
```

```python
stt = OpenAISTTService(api_key=os.environ["OPENAI_API_KEY"])
```

---

#### LLM — `OpenAILLMService`

```
TranscriptionFrame
      │
      ▼
context_aggregator.user()
      │  OpenAILLMContext  [system, ...history, user]
      ▼
OpenAILLMService  (GPT-4o, streaming)
      │
      ▼
TextFrame, TextFrame, ...  (streamed token chunks)
      │
      ▼
context_aggregator.assistant()
      │  appends full reply to context after TTS finishes
```

```python
messages = [
    {
        "role": "system",
        "content": (
            "You are a friendly and helpful voice assistant. "
            "Keep your replies concise — one or two sentences. "
            "You are in a live voice conversation, so avoid lists or markdown."
        ),
    }
]

llm = OpenAILLMService(api_key=os.environ["OPENAI_API_KEY"], model="gpt-4o")
context = OpenAILLMContext(messages)
context_aggregator = llm.create_context_aggregator(context)
```

`create_context_aggregator` returns a matched pair — `.user()` sits before the LLM and appends the user turn; `.assistant()` sits after TTS and appends the bot reply. Both share the same `context` object so conversation history accumulates correctly across turns.

---

#### TTS — `CartesiaTTSService`

```
TextFrame chunks  (streamed from LLM)
      │
      ▼
Cartesia TTS API  (voice_id selects the voice)
      │
      ▼
AudioRawFrame chunks  (streamed back as audio is synthesised)
```

```python
tts = CartesiaTTSService(
    api_key=os.environ["CARTESIA_API_KEY"],
    voice_id=os.environ.get("CARTESIA_VOICE_ID", "79a125e8-cd45-4c13-8a67-188112f4dd22"),
)
```

The default voice ID (`79a125e8...`) is "Barbershop Man". Set `CARTESIA_VOICE_ID` in `.env` to use any other voice from your Cartesia dashboard.

---

### Event handlers

```
Daily room event                    Action
─────────────────────────────────   ────────────────────────────────────────────
on_first_participant_joined    →    enable transcription for that participant
                                    inject greeting prompt → queue LLMMessagesFrame
                                    bot speaks first

on_participant_left            →    task.cancel() → pipeline shuts down cleanly
```

```python
@transport.event_handler("on_first_participant_joined")
async def on_first_participant_joined(transport, participant):
    await transport.capture_participant_transcription(participant["id"])
    messages.append({"role": "user", "content": "Please greet the user warmly."})
    await task.queue_frames([LLMMessagesFrame(messages)])

@transport.event_handler("on_participant_left")
async def on_participant_left(transport, participant, reason):
    await task.cancel()
```

`capture_participant_transcription` tells the transport to route that participant's audio through the STT service. Injecting a synthetic user message and queueing `LLMMessagesFrame` causes the LLM to respond immediately — so the bot greets the user without waiting for them to speak first.

---

### FastAPI server

```
App startup (lifespan)
      │
      ├── aiohttp.ClientSession  (shared HTTP client)
      └── DailyRESTHelper        (wraps Daily REST API)

POST /api/daily-bot/start
      │
      ├── create_room_with_tokens()  → room_url, bot_token, user_token
      ├── asyncio.create_task(run_bot(room_url, bot_token))
      └── return { room_url, token: user_token }

POST /api/daily-bot/stop?room_url=...
      │
      ├── _bot_procs[room_url].cancel()
      └── delete_room()
```

```python
@asynccontextmanager
async def lifespan(app: FastAPI):
    global _daily_helper, _http_session
    _http_session = aiohttp.ClientSession()
    _daily_helper = DailyRESTHelper(
        daily_api_key=os.environ["DAILY_API_KEY"],
        daily_api_url=os.getenv("DAILY_API_URL", "https://api.daily.co/v1"),
        aiohttp_session=_http_session,
    )
    yield
    await _http_session.close()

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

`run_bot` is spawned as an asyncio task so `/start` returns immediately — the HTTP response arrives at the browser before the bot even joins the room. `_bot_procs` maps `room_url → task` so `/stop` can cancel the right task.

---

### Daily.co room helper (`backend/api/daily.py`)

```
create_room_with_tokens()
      │
      ├── daily_helper.create_room()           → room_url  (expires in 600 s)
      ├── daily_helper.get_token(owner=True)   → bot_token
      └── daily_helper.get_token(owner=False)  → user_token
```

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

Rooms expire after 10 minutes (`expiry_seconds=600`). The bot token is `owner=True` — required for the transcription API. The user token is non-owner and is embedded in the iframe URL via `?t=<token>`.

---

### React frontend

```
DailyRoom.tsx  state machine
      │
      ├── idle     →  "Start Bot" button visible
      ├── loading  →  POST /api/daily-bot/start in flight
      ├── active   →  Daily iframe rendered  +  "Stop Bot" button
      └── error    →  error message  +  "Retry" button
```

```tsx
// backendClient.ts
const BASE = import.meta.env.VITE_BACKEND_URL ?? "http://localhost:7860";

startDailyBot()   // POST /api/daily-bot/start  → { room_url, token }
stopDailyBot()    // POST /api/daily-bot/stop?room_url=...
```

```tsx
// DailyRoom.tsx — iframe rendered once status === "active"
<iframe
  src={`${session.room_url}?t=${session.token}`}
  allow="microphone; camera; display-capture"
  title="Daily.co voice call"
  className="w-full h-[600px] rounded-xl border border-gray-700"
/>
```

`?t=<token>` is Daily's standard way to pre-authenticate an iframe user — no separate join prompt needed. The backend URL is read from `VITE_BACKEND_URL` at build time, defaulting to `http://localhost:7860`.

---

### Key files

| File | Purpose |
|------|---------|
| `backend/main.py` | FastAPI server — lifespan, `/start` + `/stop` routes, `run_bot` pipeline |
| `backend/api/daily.py` | Daily.co room/token creation and room deletion |
| `web-app/src/api/backendClient.ts` | `startDailyBot` / `stopDailyBot` HTTP calls |
| `web-app/src/components/DailyRoom.tsx` | React state machine — Start/Stop controls and Daily iframe |
| `.env.example` | Template for all required env vars |
