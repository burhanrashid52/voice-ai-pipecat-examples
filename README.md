# Example 02 — Tool Chain: Google Calendar

A Pipecat voice bot that uses function calling to read and create Google Calendar events, using Daily.co for transport, OpenAI Whisper for STT, GPT-4o for LLM, and Cartesia for TTS.

## Project Structure

```
pipecate-demo-examples/
├── backend/
│   ├── main.py                     # FastAPI app + route + bot pipeline
│   ├── requirements.txt
│   └── api/
│       ├── daily.py                # Daily.co API helper
│       └── google_calendar.py      # Google Calendar tool functions + tool list
├── web-app/
│   └── src/
│       ├── App.tsx
│       ├── api/backendClient.ts
│       └── components/CalendarBot.tsx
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
| `GOOGLE_CALENDAR_CREDENTIALS` | Google Cloud Console → APIs & Services → Credentials → Service Account → create key (JSON) → paste entire JSON as single-line string |
| `GOOGLE_CALENDAR_ID` | `primary` (service account's own calendar), or share your personal calendar with the service account email and paste its calendar ID |

#### Google Calendar setup

1. Go to [Google Cloud Console](https://console.cloud.google.com)
2. Enable the **Google Calendar API**
3. Create a **Service Account** → create and download a JSON key
4. Paste the entire JSON as `GOOGLE_CALENDAR_CREDENTIALS` (single line, no newlines)
5. Share your calendar with the service account email (`...@...iam.gserviceaccount.com`) as **Editor**, then set `GOOGLE_CALENDAR_ID` to that calendar's ID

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
3. Talk to the bot — ask about your calendar or request a new event
4. GPT-4o calls `get_upcoming_events` or `create_event` as needed; Pipecat handles the tool-call round-trip automatically
5. Click **Stop Bot** to end the session

**Example prompts:**
- "What's on my calendar today?"
- "Schedule a meeting with John at 3pm tomorrow"
- "What are my next 3 events?"

---

## Walkthrough

### The big picture

```
┌─────────────────────────────────────────────────────────────┐
│  Browser (React)                                            │
│  CalendarBot.tsx  ──POST /api/calendar-bot/start──►         │
└─────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────┐
│  FastAPI  (main.py)                                         │
│  1. create_room_with_tokens()  → room_url, tokens           │
│  2. asyncio.create_task(run_bot(...))                       │
│  3. return { room_url, token }  ──────────────────────────► │
└─────────────────────────────────────────────────────────────┘
                                │
                    ┌───────────┘
                    │  Browser embeds Daily <iframe>
                    │  User joins and speaks
                    ▼
┌─────────────────────────────────────────────────────────────┐
│  Bot pipeline  (run_bot in main.py)                         │
│                                                             │
│  DailyTransport.input()                                     │
│       │  AudioRawFrame (raw PCM)                            │
│       ▼                                                     │
│  SileroVAD  (stop_secs=0.8)                                 │
│       │  VADEvent → flushes accumulated audio               │
│       ▼                                                     │
│  OpenAISTTService  (Whisper)                                │
│       │  TranscriptionFrame  ("what's on my calendar?")     │
│       ▼                                                     │
│  context_aggregator.user()                                  │
│       │  appends user turn to context                       │
│       ▼                                                     │
│  OpenAILLMService  (GPT-4o + CALENDAR_TOOLS)                │
│       │                                                     │
│       ├── [normal reply] ──────────────────────────────────►│
│       │        TextFrame chunks → TTS                       │
│       │                                                     │
│       └── [tool call] ──────────────────────────────────►  │
│                │  FunctionCallParams dispatched to handler  │
│                ▼                                            │
│           get_upcoming_events() / create_event()            │
│                │  calls Google Calendar API                 │
│                │  result_callback(data)                     │
│                ▼                                            │
│           LLM re-runs with tool result in context           │
│                │  TextFrame chunks (natural language reply) │
│                ▼                                            │
│  CartesiaTTSService                                         │
│       │  AudioRawFrame chunks (streamed)                    │
│       ▼                                                     │
│  DailyTransport.output()                                    │
│       │  plays audio back in the room                       │
│       ▼                                                     │
│  context_aggregator.assistant()                             │
│       │  appends assistant turn to context                  │
└─────────────────────────────────────────────────────────────┘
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
   │  user joins + speaks                                    │
   │                                                         │
   │  [conversation loop — tool calls happen inside run_bot] │
   │                                                         │
   │── POST /stop ────────────►│                            │
   │                           │  task.cancel()             │
   │                           │── delete_room() ──────────►│
   │◄── { stopped: true } ─────│                            │
```

The bot token has `owner=True` (required for transcription). The user token is non-owner and is embedded in the iframe URL via `?t=<token>`.

---

### The Pipecat pipeline

```
transport.input()            ← WebRTC audio in from Daily
      │
      │  AudioRawFrame  (16 kHz PCM)
      ▼
[SileroVAD inside transport]
      │
      │  fires when 0.8s silence detected → accumulated audio released
      ▼
OpenAISTTService             ← sends audio to Whisper API
      │
      │  TranscriptionFrame  ("schedule a meeting tomorrow at 3pm")
      ▼
context_aggregator.user()    ← appends { role: "user", content: "..." }
      │
      ▼
OpenAILLMService             ← GPT-4o streaming, CALENDAR_TOOLS declared
      │
      ├──[no tool call]──────── TextFrame chunks → TTS
      │
      └──[tool call]──────────► FunctionCallParams dispatched to handler
                                      │
                                      ▼  Google Calendar API call
                                 result_callback(data)
                                      │
                                      ▼  tool result injected into context
                                 LLM re-runs → TextFrame chunks → TTS
      │
      ▼
CartesiaTTSService           ← converts text chunks to audio
      │
      │  AudioRawFrame chunks
      ▼
transport.output()           ← sends audio back into Daily room
      │
      ▼
context_aggregator.assistant()  ← appends full reply to context
```

```python
pipeline = Pipeline([
    transport.input(),              # 1. Receive audio from Daily
    stt,                            # 2. Transcribe speech → text (OpenAI Whisper)
    context_aggregator.user(),      # 3. Add user message to conversation context
    llm,                            # 4. Generate reply — may trigger tool calls
    tts,                            # 5. Convert reply → audio (Cartesia)
    transport.output(),             # 6. Send audio back to Daily
    context_aggregator.assistant(), # 7. Save assistant reply to context
])

task = PipelineTask(pipeline, params=PipelineParams(allow_interruptions=True))
runner = PipelineRunner()
await runner.run(task)
```

The pipeline is **identical to Example 01**. The only difference is what happens inside step 4 — the LLM can pause, call a registered tool, receive the result, and resume before producing audio.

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
    room_url, token, "CalendarBot",
    DailyParams(
        audio_in_enabled=True,
        audio_out_enabled=True,
        vad_enabled=True,
        vad_analyzer=SileroVADAnalyzer(params=VADParams(stop_secs=0.8)),
    ),
)
```

Unchanged from Example 01. `stop_secs=0.8` — the VAD waits 0.8 s of silence before treating the utterance as complete.

---

#### STT — `OpenAISTTService`

```
AudioRawFrame (accumulated utterance)
      │
      ▼
OpenAI Whisper API
      │
      ▼
TranscriptionFrame  ("what are my next 3 events?")
```

```python
stt = OpenAISTTService(api_key=os.environ["OPENAI_API_KEY"])
```

Unchanged from Example 01.

---

#### LLM — `OpenAILLMService` with function calling

```
TranscriptionFrame
      │
      ▼
context_aggregator.user()
      │  OpenAILLMContext  [system, ...history, user]
      │  + CALENDAR_TOOLS declaration
      ▼
OpenAILLMService  (GPT-4o, streaming)
      │
      ├── normal path ────────── TextFrame chunks
      │
      └── tool-call path ──────► FunctionCallParams
                                      │
                                      ▼
                               registered handler called
                                      │
                                 result_callback(data)
                                      │
                                      ▼
                               tool result → context
                                      │
                                      ▼
                               LLM re-runs → TextFrame chunks
```

```python
llm = OpenAILLMService(api_key=os.environ["OPENAI_API_KEY"], model="gpt-4o")

llm.register_function("get_upcoming_events", get_upcoming_events)
llm.register_function("create_event", create_event)

context = OpenAILLMContext(messages, CALENDAR_TOOLS)
context_aggregator = llm.create_context_aggregator(context)
```

`CALENDAR_TOOLS` is the OpenAI tool-call schema list from `backend/api/google_calendar.py`. Passing it to `OpenAILLMContext` tells GPT-4o what functions are available. `register_function` maps each tool name to the Python async handler Pipecat will call when the LLM requests it.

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

Unchanged from Example 01. The default voice ID (`79a125e8...`) is "Barbershop Man".

---

### How function calling works

When GPT-4o decides to call a tool, Pipecat handles the full round-trip automatically:

```
GPT-4o returns a tool-call response
      │
      ▼
Pipecat intercepts the tool-call frame
      │
      ▼
Looks up registered handler by name
      │
      ▼
Calls handler(FunctionCallParams)
      │   params.arguments       — dict of LLM-chosen args
      │   params.result_callback — async fn to return result
      │   params.llm             — the OpenAILLMService instance
      │   params.context         — the current OpenAILLMContext
      ▼
handler calls Google Calendar API
      │
await params.result_callback(data)
      │
      ▼
Pipecat injects result as { role: "tool" } message into context
      │
      ▼
LLM re-runs with updated context → produces natural language reply
```

You never write the orchestration loop — only the handler functions. **Important:** you must call `params.result_callback(...)`. Returning a value from the handler does nothing.

---

### The tool functions (`backend/api/google_calendar.py`)

#### `get_upcoming_events`

```
FunctionCallParams
      │  arguments: { max_results?: int }
      ▼
Google Calendar events().list(timeMin=now, maxResults=n)
      │
      ▼
result_callback([{ summary, start }, ...])
```

```python
async def get_upcoming_events(params: FunctionCallParams) -> None:
    max_results = int(params.arguments.get("max_results", 5))
    now = datetime.now(timezone.utc).isoformat()
    service = _get_calendar_service()
    result = service.events().list(
        calendarId=_calendar_id(),
        timeMin=now,
        maxResults=max_results,
        singleEvents=True,
        orderBy="startTime",
    ).execute()
    events = result.get("items", [])
    if not events:
        await params.result_callback([{"message": "No upcoming events found."}])
        return
    summaries = [
        {"summary": e.get("summary", "(no title)"), "start": e["start"].get("dateTime", e["start"].get("date"))}
        for e in events
    ]
    await params.result_callback(summaries)
```

#### `create_event`

```
FunctionCallParams
      │  arguments: { summary, start_time, duration_minutes? }
      ▼
Google Calendar events().insert(body={...})
      │
      ▼
result_callback({ message, event_id, start })
```

```python
async def create_event(params: FunctionCallParams) -> None:
    summary = params.arguments["summary"]
    start_time = params.arguments["start_time"]
    duration_minutes = int(params.arguments.get("duration_minutes", 60))
    start_dt = datetime.fromisoformat(start_time)
    end_dt = start_dt + timedelta(minutes=duration_minutes)
    service = _get_calendar_service()
    created = service.events().insert(calendarId=_calendar_id(), body={
        "summary": summary,
        "start": {"dateTime": start_dt.isoformat(), "timeZone": "UTC"},
        "end": {"dateTime": end_dt.isoformat(), "timeZone": "UTC"},
    }).execute()
    await params.result_callback({
        "message": f"Event '{created.get('summary')}' created.",
        "event_id": created.get("id"),
        "start": created["start"].get("dateTime"),
    })
```

#### `CALENDAR_TOOLS` — the schema declaration

```
CALENDAR_TOOLS  (passed to OpenAILLMContext)
      │
      ├── get_upcoming_events
      │       parameters: { max_results?: integer }
      │
      └── create_event
              parameters: { summary: string, start_time: string, duration_minutes?: integer }
              required:   [ summary, start_time ]
```

```python
CALENDAR_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_upcoming_events",
            "description": "Fetch the user's upcoming Google Calendar events.",
            "parameters": {
                "type": "object",
                "properties": {
                    "max_results": {"type": "integer", "description": "Maximum number of events to return (default 5)."}
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_event",
            "description": "Create a new event on the user's Google Calendar.",
            "parameters": {
                "type": "object",
                "properties": {
                    "summary": {"type": "string", "description": "Title of the event."},
                    "start_time": {"type": "string", "description": "Start time in ISO 8601 format."},
                    "duration_minutes": {"type": "integer", "description": "Duration in minutes (default 60)."},
                },
                "required": ["summary", "start_time"],
            },
        },
    },
]
```

---

### Google Calendar authentication (`backend/api/google_calendar.py`)

```
GOOGLE_CALENDAR_CREDENTIALS  (env var — full service account JSON, single line)
      │
      ▼
json.loads()  →  creds_info dict
      │
      ▼
service_account.Credentials.from_service_account_info(creds_info, scopes=[...])
      │
      ▼
googleapiclient.build("calendar", "v3", credentials=creds)
      │
      ▼
service.events().list() / .insert()
```

```python
def _get_calendar_service():
    creds_json = os.environ["GOOGLE_CALENDAR_CREDENTIALS"]
    creds_info = json.loads(creds_json)
    creds = service_account.Credentials.from_service_account_info(
        creds_info, scopes=["https://www.googleapis.com/auth/calendar"]
    )
    return build("calendar", "v3", credentials=creds)
```

We use a **service account** (not OAuth) — no browser redirect, no refresh token. The full JSON key is stored as a single-line string in `GOOGLE_CALENDAR_CREDENTIALS`. The service account must have **Editor** access to the target calendar, otherwise it can only see its own empty calendar. Set `GOOGLE_CALENDAR_ID=primary` to use the service account's own calendar, or paste the shared calendar's ID.

---

### Event handlers

```
Daily room event                    Action
─────────────────────────────────   ──────────────────────────────────────────────────────
on_first_participant_joined    →    enable transcription for that participant
                                    inject calendar greeting prompt → queue LLMMessagesFrame
                                    bot speaks first, mentions calendar capability

on_participant_left            →    task.cancel() → pipeline shuts down cleanly
```

```python
@transport.event_handler("on_first_participant_joined")
async def on_first_participant_joined(transport, participant):
    await transport.capture_participant_transcription(participant["id"])
    messages.append({
        "role": "user",
        "content": "Please greet the user and let them know you can help with their calendar.",
    })
    await task.queue_frames([LLMMessagesFrame(messages)])

@transport.event_handler("on_participant_left")
async def on_participant_left(transport, participant, reason):
    await task.cancel()
```

`capture_participant_transcription` tells the transport to route that participant's audio through the STT service. The greeting prompt is more specific than Example 01 — it primes the bot to mention calendar functionality so the user knows what to ask for.

---

### FastAPI server

```
App startup (lifespan)
      │
      ├── aiohttp.ClientSession  (shared HTTP client)
      └── DailyRESTHelper        (wraps Daily REST API)

POST /api/calendar-bot/start
      │
      ├── create_room_with_tokens()  → room_url, bot_token, user_token
      ├── asyncio.create_task(run_bot(room_url, bot_token))
      └── return { room_url, token: user_token }

POST /api/calendar-bot/stop?room_url=...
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

@app.post("/api/calendar-bot/start")
async def start():
    room_url, bot_token, user_token = await create_room_with_tokens(_daily_helper)
    _bot_procs[room_url] = asyncio.create_task(run_bot(room_url, bot_token))
    return JSONResponse({"room_url": room_url, "token": user_token})

@app.post("/api/calendar-bot/stop")
async def stop(room_url: str):
    task = _bot_procs.pop(room_url, None)
    if task:
        task.cancel()
    await delete_room(_daily_helper, room_url)
    return JSONResponse({"stopped": True})
```

Routes are `/api/calendar-bot/start` and `/api/calendar-bot/stop` (vs `/api/daily-bot/...` in Example 01). Everything else — lifespan, `_bot_procs` dict, asyncio task pattern — is identical.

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

Unchanged from Example 01. Rooms expire after 10 minutes. The bot token is `owner=True` — required for the transcription API.

---

### React frontend

```
CalendarBot.tsx  state machine
      │
      ├── idle     →  "Start Bot" button visible
      ├── loading  →  POST /api/calendar-bot/start in flight
      ├── active   →  example prompts panel + Daily iframe + "Stop Bot" button
      └── error    →  error message + "Retry" button
```

```ts
// backendClient.ts
const BASE = import.meta.env.VITE_BACKEND_URL ?? "http://localhost:7860";

startCalendarBot()   // POST /api/calendar-bot/start  → { room_url, token }
stopCalendarBot()    // POST /api/calendar-bot/stop?room_url=...
```

```tsx
// CalendarBot.tsx — active state
<div className="text-sm text-gray-400 bg-gray-800 rounded-lg px-4 py-3 border border-gray-700">
  <p className="font-medium text-gray-300 mb-1">Try asking:</p>
  <ul className="space-y-1 list-disc list-inside">
    <li>"What's on my calendar today?"</li>
    <li>"Schedule a meeting with John at 3pm tomorrow"</li>
    <li>"What are my next 3 events?"</li>
  </ul>
</div>
<iframe
  src={`${session.room_url}?t=${session.token}`}
  allow="microphone; camera; display-capture"
  title="Daily.co voice call"
  className="w-full h-[600px] rounded-xl border border-gray-700"
/>
```

The active state adds an **example prompts panel** above the iframe — absent in Example 01 — to help users discover what the bot can do. Everything else (state machine, `?t=token` iframe auth pattern, `VITE_BACKEND_URL`) is the same.

---

### What's different from Example 01

| | Example 01 | Example 02 |
|---|---|---|
| Pipeline stages | `transport → stt → llm → tts → transport` | Same (unchanged) |
| LLM context | `OpenAILLMContext(messages)` | `OpenAILLMContext(messages, CALENDAR_TOOLS)` |
| Tool functions | None | `get_upcoming_events`, `create_event` |
| External API | None | Google Calendar API (service account) |
| New env vars | — | `GOOGLE_CALENDAR_CREDENTIALS`, `GOOGLE_CALENDAR_ID` |
| New backend file | — | `backend/api/google_calendar.py` |
| API routes | `/api/daily-bot/start` + `/stop` | `/api/calendar-bot/start` + `/stop` |
| Bot greeting | Generic warm greeting | Prompts user to ask about their calendar |
| UI addition | — | Example prompts panel in active state |

Adding tools to a Pipecat bot is purely additive — register handlers and declare them in the context. The pipeline itself does not change.

---

### Key files

| File | Purpose |
|------|---------|
| `backend/main.py` | FastAPI server — lifespan, `/api/calendar-bot/start` + `/stop` routes, `run_bot` pipeline |
| `backend/api/google_calendar.py` | `get_upcoming_events`, `create_event` handlers and `CALENDAR_TOOLS` schema |
| `backend/api/daily.py` | Daily.co room/token creation and room deletion |
| `web-app/src/api/backendClient.ts` | `startCalendarBot` / `stopCalendarBot` HTTP calls |
| `web-app/src/components/CalendarBot.tsx` | React state machine — Start/Stop controls, example prompts panel, Daily iframe |
| `.env.example` | Template for all required env vars |
