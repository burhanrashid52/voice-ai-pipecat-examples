# Example 02: Tool Chain — Google Calendar Walkthrough

> **Video:** [8:46 — Example 2: Add Tools (Google Calendar)](https://www.youtube.com/watch?v=9lKkAXTh2vs&t=526s)

This document explains how function calling works in Pipecat, and how all the pieces connect to give the bot access to Google Calendar.

---

## The Big Picture

This example builds directly on Example 01. The pipeline is identical — only two things are new: **tool functions** registered on the LLM, and a **tools list** passed to the context. Everything else (transport, STT, TTS, FastAPI server) is unchanged.

```
Browser (React)
    │  POST /api/02/start
    ▼
FastAPI (app.py)
    │  Creates a Daily room, mints tokens
    │  Spawns bot.py as a subprocess
    │  Returns { room_url, user_token } to the browser
    ▼
Browser
    │  Embeds Daily room in an <iframe>
    │  User speaks: "What's on my calendar today?"
    ▼
bot.py (Pipecat pipeline)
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

## The Pipecat Pipeline

The pipeline in [`bot.py:192`](bot.py#L192) is identical to Example 01:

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

## How Function Calling Works

### 1. Declare the tools in the context

[`bot.py:129`](bot.py#L129) — The `tools` list tells GPT-4o what functions are available and what arguments they take, using the OpenAI tool-call schema:

```python
tools = [
    {
        "type": "function",
        "function": {
            "name": "get_upcoming_events",
            "description": "Fetch the user's upcoming Google Calendar events.",
            "parameters": { ... },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_event",
            "description": "Create a new event on the user's Google Calendar.",
            "parameters": { ... },
        },
    },
]
```

This list is passed to `OpenAILLMContext` at [`bot.py:189`](bot.py#L189):

```python
context = OpenAILLMContext(messages, tools)
```

### 2. Register the handler functions

[`bot.py:121`](bot.py#L121) — `register_function()` maps each tool name to a Python async function that Pipecat will call when the LLM requests it:

```python
llm.register_function("get_upcoming_events", get_upcoming_events)
llm.register_function("create_event", create_event)
```

### 3. Handler signature

Each handler receives a single `FunctionCallParams` object ([`bot.py:47`](bot.py#L47)):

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

**Important:** you must call `params.result_callback(...)` — that's how the result gets injected back into the LLM context for the next generation step. Returning a value from the function does nothing.

### 4. What Pipecat does automatically

When GPT-4o decides to call a tool:

1. Pipecat intercepts the tool-call response from the LLM stream
2. Looks up the registered handler by name
3. Calls the handler with the LLM-chosen arguments
4. Waits for `result_callback` to be called
5. Injects the result as a `tool` role message into the context
6. Re-runs the LLM with the updated context so it can produce a natural language response

You don't write any of that orchestration — it's all handled by `OpenAILLMService`.

---

## The Tool Functions

### `get_upcoming_events` — [`bot.py:47`](bot.py#L47)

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

    events = result.get("items", [])
    summaries = [{"summary": e.get("summary"), "start": e["start"].get("dateTime")} for e in events]
    await params.result_callback(summaries)
```

### `create_event` — [`bot.py:77`](bot.py#L77)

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

## Google Calendar Authentication

[`bot.py:33`](bot.py#L33) — We use a **service account** (not OAuth). The full service account JSON is stored as a single-line string in `GOOGLE_CALENDAR_CREDENTIALS`:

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

## The System Prompt

[`bot.py:174`](bot.py#L174) — The system prompt tells the LLM it has calendar access and how to behave in a voice context:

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
            f"Today's date and time (UTC): {datetime.now(timezone.utc).strftime(...)}."
        ),
    }
]
```

The current date/time is injected at bot startup so the LLM can reason about relative times ("tomorrow", "next Monday") when generating `start_time` arguments for `create_event`.

---

## Data Flow Diagram

```
┌─────────────────────────────────────────────────────────────────────┐
│ Browser                                                             │
│  React app  ──POST /api/02/start──▶  FastAPI (app.py)              │
│                                          │                          │
│                                          │ subprocess.Popen(bot.py) │
│                                          │                          │
│  { room_url, token } ◀───────────────────┘                         │
│       │                                                             │
│  <iframe src=room_url?t=token>                                      │
└─────────────────┬───────────────────────────────────────────────────┘
                  │ WebRTC (Daily.co)
┌─────────────────▼───────────────────────────────────────────────────┐
│ bot.py (subprocess)                                                 │
│                                                                     │
│  DailyTransport.input()                                             │
│       │ AudioRawFrame                                               │
│  SileroVAD detects end of speech                                    │
│       │                                                             │
│  OpenAISTTService (Whisper)                                         │
│       │ TranscriptionFrame("What's on my calendar today?")          │
│  context_aggregator.user()                                          │
│       │ OpenAILLMContextFrame (messages + tools)                    │
│  OpenAILLMService (GPT-4o)                                          │
│       │                                                             │
│       │ ── tool call: get_upcoming_events({max_results: 5}) ──▶    │
│       │         Google Calendar API                                 │
│       │ ◀── result: [{summary: "Standup", start: "09:00"}, ...] ── │
│       │                                                             │
│       │ TextFrame("You have a standup at 9am...")                   │
│  CartesiaTTSService                                                 │
│       │ AudioRawFrame                                               │
│  DailyTransport.output()                                            │
│       │ audio back into Daily room                                  │
└─────────────────────────────────────────────────────────────────────┘
                  │ WebRTC (Daily.co)
┌─────────────────▼───────────────────────────────────────────────────┐
│ Browser — user hears the response                                   │
└─────────────────────────────────────────────────────────────────────┘
```

---

## What's Different from Example 01

| | Example 01 | Example 02 |
|---|---|---|
| Pipeline | `transport → stt → llm → tts → transport` | Same |
| LLM context | `OpenAILLMContext(messages)` | `OpenAILLMContext(messages, tools)` |
| Tool functions | None | `get_upcoming_events`, `create_event` |
| External API | None | Google Calendar API (service account) |
| New env vars | — | `GOOGLE_CALENDAR_CREDENTIALS`, `GOOGLE_CALENDAR_ID` |

Adding tools to a Pipecat bot is purely additive — you register functions and declare them in the context. The pipeline itself does not change.

---

## Key Files

| File | Purpose |
|------|---------|
| [`backend/app.py`](../../app.py) | FastAPI server — `/api/02/start` and `/api/02/stop` routes |
| [`backend/examples/02_tool_chain/bot.py`](bot.py) | Pipecat pipeline with Google Calendar tool functions |
| [`web-app/src/api/backendClient.ts`](../../../web-app/src/api/backendClient.ts) | `startBot02` / `stopBot02` HTTP calls |
| [`web-app/src/components/CalendarBot.tsx`](../../../web-app/src/components/CalendarBot.tsx) | React UI — Start/Stop controls, Daily iframe, example prompts |
| [`.env.example`](../../../.env.example) | Template including `GOOGLE_CALENDAR_CREDENTIALS` and `GOOGLE_CALENDAR_ID` |
