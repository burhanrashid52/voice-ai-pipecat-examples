# Example 07 — Human Avatar: Tavus CVI (iframe)

A Pipecat voice + calendar bot with a **talking video avatar** powered by [Tavus CVI](https://tavus.io). The backend uses `TavusTransport` — no Daily.co room is created manually. Tavus manages the conversation room internally and returns a `conversation_url`. The browser embeds this URL in an `<iframe>`, giving the user a full Tavus-hosted avatar experience.

## Project Structure

```
pipecate-demo-examples/
├── backend/
│   ├── main.py                         # FastAPI app + Tavus routes + bot pipeline
│   ├── requirements.txt
│   └── api/
│       ├── tavus.py                    # Tavus REST helpers (create_conversation, end_conversation)
│       └── google_calendar.py          # Google Calendar tool functions + tool list
├── web-app/
│   └── src/
│       ├── App.tsx
│       ├── api/backendClient.ts
│       └── components/TavusAvatar.tsx  # Start Avatar + iframe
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
| `TAVUS_PERSONA_ID` | *(optional)* Tavus Dashboard → Personas — defaults to `pipecat-stream` |
| `GOOGLE_CALENDAR_CREDENTIALS` | Google Cloud Console → Service Account JSON (single-line) |
| `GOOGLE_CALENDAR_ID` | `primary` or your shared calendar ID |

No `DAILY_API_KEY`, no Firebase needed.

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

Open http://localhost:5173, click **Start Avatar**, and wait a few seconds for the avatar to appear.

---

## How it works

1. Click **Start Avatar** — backend calls Tavus REST API to create a conversation, gets back `conversation_id` and `conversation_url`
2. Backend spawns the `TavusTransport` bot pipeline as an asyncio task
3. Browser embeds `conversation_url` in an `<iframe>` — Tavus handles UI, video rendering, and lip-sync
4. Talk to the avatar — audio goes through Pipecat: STT → LLM (+calendar tools) → TTS → Tavus lip-sync
5. Click **Stop Avatar** to end the session

---

## Walkthrough

### The big picture

```
┌──────────────────────────────────────────────────────────────────┐
│  Browser (React)                                                 │
│  TavusAvatar.tsx  ──POST /api/avatar-iframe/start──►             │
└──────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌──────────────────────────────────────────────────────────────────┐
│  FastAPI  (main.py)                                              │
│  1. create_conversation()  → conversation_id, conversation_url  │
│  2. asyncio.create_task(run_bot(conversation_url))              │
│  3. return { conversation_id, conversation_url }  ───────────►  │
└──────────────────────────────────────────────────────────────────┘
                │                              │
                │                              ▼
                │                 Browser embeds <iframe src={conversation_url}>
                │                 User sees Tavus avatar UI, speaks
                │
                ▼  TavusTransport connects to Tavus room (WebRTC via Daily.co)
┌──────────────────────────────────────────────────────────────────┐
│  Bot pipeline  (run_bot in main.py)                              │
│                                                                  │
│  TavusTransport.input()                                          │
│       │  AudioRawFrame (user's voice from Tavus room)           │
│       ▼                                                          │
│  SileroVAD → STT → LLM (+tools) → TTS                           │
│       │  AudioRawFrame (TTS output)                              │
│       ▼                                                          │
│  TavusTransport.output()                                         │
│       │  sends TTS audio to Tavus → avatar lip-syncs             │
└──────────────────────────────────────────────────────────────────┘
```

---

### Session lifecycle

```
Browser                 FastAPI                 Tavus API
   │                       │                       │
   │── POST /start ────────►                       │
   │                       │── POST /v2/conversations ──────────────►
   │                       │   { replica_id, persona_id }           │
   │                       │◄── { conversation_id,                  │
   │                       │      conversation_url } ───────────────│
   │                       │                       │
   │                       │  asyncio.create_task(run_bot(conv_url))│
   │                       │  TavusTransport connects to conv room  │
   │                       │                       │
   │◄── { conversation_id, │                       │
   │      conversation_url }│                      │
   │                       │                       │
   │  <iframe src={conv_url}>                      │
   │  user joins + speaks  │                       │
   │                       │                       │
   │── POST /stop ─────────►                       │
   │   conversation_id=... │  task.cancel()        │
   │                       │── POST /v2/conversations/{id}/end ─────►
   │◄── { stopped } ───────│                       │
```

---

### The Pipecat pipeline

```
TavusTransport.input()      ← user audio from Tavus room (WebRTC via Daily.co)
      │
      │  AudioRawFrame
      ▼
[SileroVAD via LLMContextAggregatorPair]
      │  user_params=LLMUserAggregatorParams(vad_analyzer=...)
      ▼
OpenAISTTService  (Whisper)       → TranscriptionFrame
      │
      ▼
context_aggregator.user()
      │  LLMContext  [system (added on_client_connected), ...history, user]
      ▼
OpenAILLMService  (GPT-4o + CALENDAR_TOOLS)
      │
      ├──[tool call]──────────► Calendar API → result_callback
      └──[text chunks]────────► CartesiaTTSService
                                      │
                                      │  AudioRawFrame chunks
                                      ▼
                          TavusTransport.output()
                                      │  audio → Tavus avatar lip-sync
```

```python
transport = TavusTransport(
    bot_name="PipecatBot",
    api_key=os.environ["TAVUS_API_KEY"],
    replica_id=os.environ["TAVUS_REPLICA_ID"],
    persona_id=os.environ.get("TAVUS_PERSONA_ID", "pipecat-stream"),
    session=session,   # aiohttp.ClientSession
    params=TavusParams(
        audio_in_enabled=True,
        audio_out_enabled=True,
        microphone_out_enabled=False,   # bot doesn't use local mic
    ),
)
```

`microphone_out_enabled=False` tells `TavusTransport` not to capture local microphone audio on the backend — the bot's audio input comes from the remote participant (the user in the iframe).

---

### Key components

#### Transport — `TavusTransport`

```
Tavus CVI room  (built on Daily.co WebRTC)
      │  user audio stream
      ▼
TavusTransport
      ├── input()   →  AudioRawFrame (user speech) into pipeline
      ├── VAD       →  handled by LLMContextAggregatorPair (not transport params)
      └── output()  ←  AudioRawFrame (TTS) → Tavus lip-sync engine
```

`TavusTransport` is a thin wrapper around Daily.co's WebRTC stack, pre-configured for Tavus rooms. The `conversation_url` is a `tavus.daily.co/...` room. Pipecat connects to it as a participant — the same way a user would join via the iframe, except the bot doesn't have a video track.

---

#### Context setup — `LLMContext` + `LLMContextAggregatorPair`

```python
context = LLMContext(tools=CALENDAR_TOOLS)
context_aggregator = LLMContextAggregatorPair(
    context,
    user_params=LLMUserAggregatorParams(
        vad_analyzer=SileroVADAnalyzer(params=VADParams(stop_secs=0.8)),
    ),
)
```

Unlike Examples 01–05 which use `OpenAILLMContext` + `llm.create_context_aggregator()`, this example uses the lower-level `LLMContext` + `LLMContextAggregatorPair`. The difference: VAD is passed to the *aggregator* (`LLMUserAggregatorParams`) rather than to the transport. Both approaches are equivalent — this pattern is common when the transport doesn't natively support VAD params.

The system prompt is added dynamically in the `on_client_connected` handler (not at construction time):

```python
@transport.event_handler("on_client_connected")
async def on_client_connected(transport, participant):
    context.add_message({"role": "system", "content": "You are a friendly AI avatar..."})
    context.add_message({"role": "user", "content": "Please greet the user warmly..."})
    await task.queue_frames([LLMRunFrame()])
```

`LLMRunFrame` triggers the LLM immediately (no waiting for user speech) — same effect as `LLMMessagesFrame` in earlier examples.

---

#### Tavus REST helper (`backend/api/tavus.py`)

```
create_conversation()
      │
      ▼
POST https://tavusapi.com/v2/conversations
      { replica_id, persona_id }
      │
      ▼
{ conversation_id, conversation_url }

end_conversation(conversation_id)
      │
      ▼
POST https://tavusapi.com/v2/conversations/{id}/end
```

```python
async def create_conversation() -> tuple[str, str]:
    async with aiohttp.ClientSession() as session:
        async with session.post(
            "https://tavusapi.com/v2/conversations",
            headers={"x-api-key": os.environ["TAVUS_API_KEY"], "Content-Type": "application/json"},
            json={"replica_id": os.environ["TAVUS_REPLICA_ID"], "persona_id": os.environ.get("TAVUS_PERSONA_ID", "pipecat-stream")},
        ) as resp:
            data = await resp.json()
    return data["conversation_id"], data["conversation_url"]
```

---

### Event handlers

```
Tavus event                         Action
─────────────────────────────────   ───────────────────────────────────────────────────
on_client_connected            →    context.add_message(system prompt)
                                    context.add_message(greeting prompt)
                                    queue LLMRunFrame → bot speaks first

on_client_disconnected         →    task.cancel()
```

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
App startup (lifespan)
      │
      └── aiohttp.ClientSession  (shared)

POST /api/avatar-iframe/start
      │
      ├── create_conversation()  → conversation_id, conversation_url
      ├── asyncio.create_task(run_bot(conversation_url))
      └── return { conversation_id, conversation_url }

POST /api/avatar-iframe/stop?conversation_id=...
      │
      ├── task.cancel()
      └── end_conversation(conversation_id)
```

```python
@app.post("/api/avatar-iframe/start")
async def start():
    conversation_id, conversation_url = await create_conversation()
    _bot_procs[conversation_id] = asyncio.create_task(run_bot(conversation_url))
    return JSONResponse({"conversation_id": conversation_id, "conversation_url": conversation_url})
```

---

### React frontend

```
TavusAvatar.tsx  state machine
      │
      ├── idle     →  "Start Avatar" button
      ├── loading  →  "Starting avatar — this may take a few seconds…"
      ├── active   →  <iframe src={conversation_url}> + "Stop Avatar" button
      └── error    →  error message + "Retry"
```

```ts
// backendClient.ts
startAvatarIframe()                       // POST /api/avatar-iframe/start → { conversation_id, conversation_url }
stopAvatarIframe(conversation_id)         // POST /api/avatar-iframe/stop?conversation_id=...
```

```tsx
<iframe
  src={session.conversation_url}
  allow="microphone; camera; display-capture"
  title="Tavus avatar conversation"
  className="w-full h-[600px] rounded-xl border border-gray-700"
/>
```

The `conversation_url` is a `tavus.daily.co/...` URL. Unlike the Daily examples, there is no `?t=token` — Tavus rooms are publicly joinable via the URL alone. The iframe renders Tavus's built-in UI including the avatar video and controls.

---

### What's different from Example 06

| | Example 06 | Example 07 |
|---|---|---|
| Transport | `FastAPIWebsocketTransport` + Recall | `TavusTransport` |
| Audio source | Meeting mixed audio via Recall WS | User in Tavus conversation room |
| Avatar | None (audio-only) | Tavus video avatar with lip-sync |
| Web UI | Meeting URL input + transcript | `<iframe>` embedding Tavus conversation |
| Firebase | Required (transcript) | Not used |
| Context type | `LLMContext` + `LLMContextAggregatorPair` | `LLMContext` + `LLMContextAggregatorPair` |
| Session start | Recall deploys a bot | Tavus creates a conversation room |
| New env vars | `RECALLAI_*` | `TAVUS_API_KEY`, `TAVUS_REPLICA_ID`, `TAVUS_PERSONA_ID` |

---

### Key files

| File | Purpose |
|------|---------|
| `backend/main.py` | FastAPI server — lifespan, `/api/avatar-iframe/start` + `/stop` routes, `run_bot` pipeline |
| `backend/api/tavus.py` | `create_conversation`, `end_conversation` Tavus REST helpers |
| `backend/api/google_calendar.py` | Calendar tool functions and `CALENDAR_TOOLS` schema |
| `web-app/src/components/TavusAvatar.tsx` | React state machine — Start Avatar, iframe embed, Stop Avatar |
| `web-app/src/api/backendClient.ts` | `startAvatarIframe` / `stopAvatarIframe` HTTP calls |
| `.env.example` | Template for all required env vars |
