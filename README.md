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

This example builds directly on Example 01. The pipeline is identical — only two things are new: **tool functions** registered on the LLM, and a **tools list** passed to the context. Everything else (transport, STT, TTS, FastAPI server) is unchanged.

```
Browser (React)
    │  POST /api/calendar-bot/start
    ▼
FastAPI (main.py)
    │  Creates a Daily room, mints tokens
    │  Spawns bot pipeline as an asyncio task
    │  Returns { room_url, token } to the browser
    ▼
Browser
    │  Embeds Daily room in an <iframe>
    │  User speaks: "What's on my calendar today?"
    ▼
bot pipeline (main.py)
    │  DailyTransport → STT → context_aggregator.user() → LLM
    │
    │  GPT-4o decides to call get_upcoming_events()
    │       │
    │       ▼  [tool call — leaves the pipeline momentarily]
    │  get_upcoming_events() fetches events from Google Calendar API
    │  result_callback() injects the result back into the LLM context
    │       │
    │       ▼  [LLM continues with tool result in context]
    │  LLM generates a natural language reply
    │  → TTS → DailyTransport → user hears the response
    ▼
Browser (user hears "You have a standup at 10am and lunch with Sarah at noon")
```

---

### The Pipecat pipeline

The pipeline in `main.py` is identical to Example 01:

```python
Pipeline([
    transport.input(),              # 1. Receive audio from Daily
    stt,                            # 2. Transcribe speech → text (OpenAI Whisper)
    context_aggregator.user(),      # 3. Add user message to conversation context
    llm,                            # 4. Generate reply — may trigger tool calls
    tts,                            # 5. Convert reply → audio (Cartesia)
    transport.output(),             # 6. Send audio back to Daily
    context_aggregator.assistant(), # 7. Save assistant reply to context
])
```

The only difference is what happens *inside* step 4 — the LLM can now pause, call a tool, and resume with the tool result before producing a response.

---

### How function calling works

#### 1. Declare the tools in the context

The `CALENDAR_TOOLS` list in `backend/api/google_calendar.py` tells GPT-4o what functions are available and what arguments they take, using the OpenAI tool-call schema. It is passed to `OpenAILLMContext` in `main.py`:

```python
context = OpenAILLMContext(messages, CALENDAR_TOOLS)
```

#### 2. Register the handler functions

`register_function()` maps each tool name to a Python async function that Pipecat will call when the LLM requests it:

```python
llm.register_function("get_upcoming_events", get_upcoming_events)
llm.register_function("create_event", create_event)
```

#### 3. Handler signature

Each handler receives a single `FunctionCallParams` object and must call `params.result_callback(result)` to return the result to the LLM:

```python
async def get_upcoming_events(params: FunctionCallParams) -> None:
    max_results = int(params.arguments.get("max_results", 5))
    # ... call Google Calendar API ...
    await params.result_callback(summaries)
```

| Field | What it contains |
|-------|-----------------|
| `params.arguments` | Dict of arguments the LLM chose to pass (e.g. `{"max_results": 5}`) |
| `params.result_callback` | Async callable — call this with your result to return it to the LLM |
| `params.llm` | The `OpenAILLMService` instance |
| `params.context` | The current `OpenAILLMContext` |

**Important:** you must call `params.result_callback(...)` — that's how the result gets injected back into the LLM context. Returning a value from the function does nothing.

#### 4. What Pipecat does automatically

When GPT-4o decides to call a tool:

1. Pipecat intercepts the tool-call response from the LLM stream
2. Looks up the registered handler by name
3. Calls the handler with the LLM-chosen arguments
4. Waits for `result_callback` to be called
5. Injects the result as a `tool` role message into the context
6. Re-runs the LLM with the updated context so it can produce a natural language response

You don't write any of that orchestration — it's all handled by `OpenAILLMService`.

---

### The tool functions (`backend/api/google_calendar.py`)

#### `get_upcoming_events`

Fetches upcoming events from Google Calendar:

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
    summaries = [{"summary": e.get("summary"), "start": e["start"].get("dateTime")} for e in result.get("items", [])]
    await params.result_callback(summaries)
```

#### `create_event`

Creates a new event on the calendar:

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
    await params.result_callback({"message": f"Event '{created['summary']}' created."})
```

---

### Google Calendar authentication

We use a **service account** (not OAuth). The full service account JSON is stored as a single-line string in `GOOGLE_CALENDAR_CREDENTIALS`:

```python
def _get_calendar_service():
    creds_json = os.environ["GOOGLE_CALENDAR_CREDENTIALS"]
    creds_info = json.loads(creds_json)
    creds = service_account.Credentials.from_service_account_info(
        creds_info, scopes=["https://www.googleapis.com/auth/calendar"]
    )
    return build("calendar", "v3", credentials=creds)
```

The service account needs to be shared on the target calendar with **Editor** permissions, otherwise it can only see its own (empty) calendar. Set `GOOGLE_CALENDAR_ID` to the calendar's ID, or `primary` to use the service account's own calendar.

---

### The system prompt

The system prompt tells the LLM it has calendar access and how to behave in a voice context. The current date/time is injected at bot startup so the LLM can reason about relative times ("tomorrow", "next Monday") when generating `start_time` arguments for `create_event`:

```python
messages = [
    {
        "role": "system",
        "content": (
            "You are a helpful voice assistant with access to the user's Google Calendar. "
            "You can fetch upcoming events and create new events using the tools provided. "
            "Keep replies concise — one or two sentences. "
            "When reporting events, read them naturally (e.g. 'You have a team standup at 10am'). "
            "When asked to create an event, confirm what you created. "
            "You are in a live voice conversation, so avoid lists or markdown. "
            f"Today's date and time (UTC): {datetime.now(timezone.utc).strftime('%A, %B %d, %Y at %H:%M UTC')}."
        ),
    }
]
```

---

### What's different from Example 01

| | Example 01 | Example 02 |
|---|---|---|
| Pipeline | `transport → stt → llm → tts → transport` | Same |
| LLM context | `OpenAILLMContext(messages)` | `OpenAILLMContext(messages, CALENDAR_TOOLS)` |
| Tool functions | None | `get_upcoming_events`, `create_event` |
| External API | None | Google Calendar API (service account) |
| New env vars | — | `GOOGLE_CALENDAR_CREDENTIALS`, `GOOGLE_CALENDAR_ID` |

Adding tools to a Pipecat bot is purely additive — you register functions and declare them in the context. The pipeline itself does not change.

---

### Key files

| File | Purpose |
|------|---------|
| `backend/main.py` | FastAPI server — `/api/calendar-bot/start` and `/api/calendar-bot/stop` routes + bot pipeline |
| `backend/api/google_calendar.py` | `get_upcoming_events`, `create_event` tool functions and `CALENDAR_TOOLS` list |
| `backend/api/daily.py` | Daily.co room/token creation helper |
| `web-app/src/api/backendClient.ts` | `startCalendarBot` / `stopCalendarBot` HTTP calls |
| `web-app/src/components/CalendarBot.tsx` | React UI — Start/Stop controls, Daily iframe, example prompts |
| `.env.example` | Template for all required env vars |
