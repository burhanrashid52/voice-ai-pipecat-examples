# Example 03 — Observers: Live Transcript via Firebase

A Pipecat voice + calendar bot that uses a **pipeline observer** to capture every user utterance, bot reply, and tool call result and push them in real time to Firebase Realtime Database — displayed as a live transcript panel in the browser.

## Project Structure

```
pipecate-demo-examples/
├── backend/
│   ├── main.py                         # FastAPI app + route + bot pipeline
│   ├── requirements.txt
│   └── api/
│       ├── daily.py                    # Daily.co API helper
│       ├── google_calendar.py          # Google Calendar tool functions + tool list
│       └── firebase_observer.py        # FirebaseTranscriptObserver + init helpers
├── web-app/
│   └── src/
│       ├── App.tsx                     # Composes sidebar + main (no router)
│       ├── api/backendClient.ts
│       └── components/
│           └── ObserversUI.tsx         # Bot controls + iframe + TranscriptPanel export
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
| `GOOGLE_CALENDAR_CREDENTIALS` | Google Cloud Console → Service Account JSON (single-line string) |
| `GOOGLE_CALENDAR_ID` | `primary` or your shared calendar ID |
| `FIREBASE_SERVICE_ACCOUNT` | Firebase Console → Project Settings → Service Accounts → Generate key (JSON, single line) |
| `VITE_FIREBASE_DATABASE_URL` | Firebase Console → Realtime Database → copy the URL |

#### Firebase setup

1. Go to [Firebase Console](https://console.firebase.google.com) → create/select a project
2. Enable **Realtime Database** (start in test mode)
3. Go to Project Settings → Service Accounts → **Generate new private key** → paste JSON as `FIREBASE_SERVICE_ACCOUNT`
4. Copy the Database URL (`https://your-project-default-rtdb.firebaseio.com`) → set as `VITE_FIREBASE_DATABASE_URL`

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

Open http://localhost:5173

## How it works

1. Click **Start Bot** — backend creates a Daily room and spawns the pipeline with a `FirebaseTranscriptObserver` attached
2. Daily iframe loads — join and speak; the transcript panel updates in real time as frames flow through the observer
3. Tool calls (calendar reads/writes) also appear in the transcript panel as amber "Tool Call" entries
4. Click **Stop Bot** to end the session

---

## Walkthrough

### The big picture

```
┌─────────────────────────────────────────────────────────────────┐
│  Browser (React)                                                │
│  ObserversUI.tsx  ──POST /api/transcript-bot/start──►           │
│  TranscriptPanel (from ObserversUI.tsx) ──subscribes Firebase──►│
└─────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│  FastAPI  (main.py)                                             │
│  1. create_room_with_tokens()  → room_url, tokens               │
│  2. session_id = uuid4().hex                                    │
│  3. asyncio.create_task(run_bot(room_url, bot_token, session_id))│
│  4. return { room_url, token, session_id }  ──────────────────► │
└─────────────────────────────────────────────────────────────────┘
                                │
                    ┌───────────┘
                    │  Browser embeds Daily <iframe>
                    │  User joins and speaks
                    ▼
┌─────────────────────────────────────────────────────────────────┐
│  Bot pipeline  (run_bot in main.py)                             │
│                                                                 │
│  DailyTransport.input()                                         │
│       │  AudioRawFrame                                          │
│       ▼                                                         │
│  SileroVAD → STT → context_aggregator.user() → LLM             │
│                          │                                      │
│                          ├── [tool call] → Calendar API         │
│                          │       └── observer.write_tool_result()│
│                          │                                      │
│                          └── TextFrame chunks → TTS             │
│                                                                 │
│  DailyTransport.output()                                        │
│                                                                 │
│  ◄── observers=[FirebaseTranscriptObserver] ──────────────────► │
│       │  watches every frame flowing through the pipeline       │
│       │  TranscriptionFrame  → Firebase messages/user           │
│       │  LLMTextFrame        → buffered                         │
│       │  LLMFullResponseEnd  → Firebase messages/assistant      │
│       │  tool results        → Firebase messages/tool           │
└─────────────────────────────────────────────────────────────────┘
                                │
                                ▼  Firebase Realtime DB
                                │
                    Browser transcript panel updates live
```

---

### Session lifecycle

```
Browser                     FastAPI                     Daily API       Firebase
   │                           │                            │               │
   │── POST /start ───────────►│                            │               │
   │                           │── create_room() ──────────►│               │
   │                           │── get_tokens() ───────────►│               │
   │                           │  session_id = uuid4()      │               │
   │                           │  run_bot(task + observer)  │               │
   │                           │                            │               │
   │◄── { room_url, token,     │                            │               │
   │      session_id } ────────│                            │               │
   │                           │                            │               │
   │  embed iframe + join ──────────────────────────────────►               │
   │  subscribe Firebase ───────────────────────────────────────────────────►
   │                           │                            │               │
   │  [speech] → pipeline → observer ─────────────────────────── pushes ──►│
   │                           │                            │               │
   │  transcript panel ◄────────────────────────────────────────── onValue ─│
   │                           │                            │               │
   │── POST /stop ────────────►│  task.cancel()             │               │
   │                           │── delete_room() ──────────►│               │
   │◄── { stopped: true } ─────│                            │               │
```

The `/start` response now includes `session_id` so the browser knows which Firebase path to subscribe to.

---

### The Pipecat pipeline

```
transport.input()            ← WebRTC audio from Daily
      │
      ▼
[SileroVAD]  (stop_secs=0.8)
      │
      ▼
OpenAISTTService             → TranscriptionFrame
      │                           │
      │                           ▼ observer sees TranscriptionFrame (finalized)
      │                             → buffers user text
      ▼
context_aggregator.user()
      │
      ▼
OpenAILLMService  (GPT-4o + CALENDAR_TOOLS)
      │
      │                        observer sees LLMFullResponseStartFrame → reset buffer
      │                        observer sees LLMTextFrame              → append to buffer
      │                        observer sees LLMFullResponseEndFrame   → write assistant msg
      │
      ├──[tool call]──────────► get_upcoming_events_tracked / create_event_tracked
      │                              └── calls real tool + observer.write_tool_result()
      │
      ├──[text chunks]────────► CartesiaTTSService → AudioRawFrame chunks
      │
      ▼
transport.output()
      │
      ▼
context_aggregator.assistant()
```

```python
task = PipelineTask(
    pipeline,
    params=PipelineParams(allow_interruptions=True),
    observers=[observer],   # ← the only addition vs Example 02
)
```

The observer is passed to `PipelineTask` via `observers=[...]`. Pipecat calls `observer.on_push_frame(data)` for every frame pushed through the pipeline — no modifications to the pipeline stages themselves.

---

### Key components

#### Transport — `DailyTransport`

```
Daily.co room (WebRTC)
      │
      ▼
DailyTransport  (audio_in + audio_out + SileroVAD)
      ├── input()  →  AudioRawFrame into pipeline
      └── output() ←  AudioRawFrame from TTS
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

Unchanged from Example 02.

---

#### Observer — `FirebaseTranscriptObserver`

```
BaseObserver.on_push_frame(data: FramePushed)
      │
      ├── TranscriptionFrame (finalized=True)
      │       → _user_text_buffer.append(frame.text)
      │
      ├── UserStoppedSpeakingFrame
      │       → _write_message("user", joined buffer)
      │       → clear buffer
      │
      ├── LLMFullResponseStartFrame
      │       → _bot_text_buffer = []
      │
      ├── LLMTextFrame
      │       → _bot_text_buffer.append(frame.text)
      │
      ├── LLMFullResponseEndFrame
      │       → _write_message("assistant", joined buffer)
      │       → clear buffer
      │
      └── (tool results via write_tool_result())
              → _write_message("tool", "[tool_name] {json}")

_write_message()
      │
      ▼
Firebase: sessions/{session_id}/messages/{push_id}
      { role, text, ts }
```

```python
class FirebaseTranscriptObserver(BaseObserver):
    async def on_push_frame(self, data: FramePushed):
        frame = data.frame

        if isinstance(frame, TranscriptionFrame) and frame.finalized:
            self._user_text_buffer.append(frame.text.strip())
        elif isinstance(frame, UserStoppedSpeakingFrame):
            if self._user_text_buffer:
                self._write_message("user", " ".join(self._user_text_buffer))
                self._user_text_buffer = []
        elif isinstance(frame, LLMFullResponseStartFrame):
            self._bot_text_buffer = []
        elif isinstance(frame, LLMTextFrame):
            self._bot_text_buffer.append(frame.text)
        elif isinstance(frame, LLMFullResponseEndFrame):
            full_text = "".join(self._bot_text_buffer).strip()
            if full_text:
                self._write_message("assistant", full_text)
            self._bot_text_buffer = []

    def write_tool_result(self, tool_name: str, result):
        self._write_message("tool", f"[{tool_name}] {json.dumps(result)}")

    def _write_message(self, role: str, text: str):
        self._session_ref.child("messages").push({"role": role, "text": text, "ts": int(time.time() * 1000)})
```

The key insight: `on_push_frame` is called for every frame the pipeline processes, but the observer only acts on the specific frame types it cares about. No pipeline stages are modified.

---

#### Tool functions (wrapped)

Tool functions are wrapped before registration to also push results to Firebase:

```python
async def get_upcoming_events_tracked(params: FunctionCallParams) -> None:
    await get_upcoming_events(params)  # calls real implementation + result_callback
    observer.write_tool_result("get_upcoming_events", params.arguments)

async def create_event_tracked(params: FunctionCallParams) -> None:
    await create_event(params)
    observer.write_tool_result("create_event", params.arguments)

llm.register_function("get_upcoming_events", get_upcoming_events_tracked)
llm.register_function("create_event", create_event_tracked)
```

The wrapper delegates to the real function first (which calls `result_callback`), then synchronously pushes the tool call record to Firebase.

---

#### Firebase initialisation (`backend/api/firebase_observer.py`)

```
FIREBASE_SERVICE_ACCOUNT  (env var — full service account JSON, single line)
      │
      ▼
json.loads()  →  creds_info dict
      │
      ▼
firebase_admin.initialize_app(cred, { databaseURL })
      │
      ▼
db.reference("sessions/{session_id}")  → session_ref
      │
      ├── session_ref.child("status").set("active")
      └── session_ref.child("messages").push({ role, text, ts })
```

```python
def init_firebase():
    if firebase_admin._apps:
        return  # idempotent — safe to call per-session
    cred = credentials.Certificate(json.loads(os.environ["FIREBASE_SERVICE_ACCOUNT"]))
    firebase_admin.initialize_app(cred, {"databaseURL": os.environ["VITE_FIREBASE_DATABASE_URL"]})
```

`init_firebase()` is idempotent — it checks `firebase_admin._apps` before initialising so calling it once per `run_bot` invocation is safe.

---

### Event handlers

```
Daily room event                    Action
─────────────────────────────────   ─────────────────────────────────────────────────────
on_first_participant_joined    →    enable transcription for that participant
                                    inject greeting prompt → queue LLMMessagesFrame
                                    bot greets user and mentions calendar

on_participant_left            →    session_ref.child("status").set("ended")
                                    task.cancel()
```

```python
@transport.event_handler("on_first_participant_joined")
async def on_first_participant_joined(transport, participant):
    await transport.capture_participant_transcription(participant["id"])
    messages.append({"role": "user", "content": "Please greet the user and let them know you can help with their calendar."})
    await task.queue_frames([LLMMessagesFrame(messages)])

@transport.event_handler("on_participant_left")
async def on_participant_left(transport, participant, reason):
    session_ref.child("status").set("ended")
    await task.cancel()
```

The `on_participant_left` handler now also writes `status=ended` to Firebase before cancelling — the browser can watch this node to detect session end without polling.

---

### FastAPI server

```
App startup (lifespan)
      │
      ├── aiohttp.ClientSession
      └── DailyRESTHelper

POST /api/transcript-bot/start
      │
      ├── create_room_with_tokens()  → room_url, bot_token, user_token
      ├── session_id = uuid4().hex
      ├── asyncio.create_task(run_bot(room_url, bot_token, session_id))
      └── return { room_url, token, session_id }

POST /api/transcript-bot/stop?room_url=...
      │
      ├── _bot_procs[room_url].cancel()
      └── delete_room()
```

```python
@app.post("/api/transcript-bot/start")
async def start():
    room_url, bot_token, user_token = await create_room_with_tokens(_daily_helper)
    session_id = uuid.uuid4().hex
    _bot_procs[room_url] = asyncio.create_task(run_bot(room_url, bot_token, session_id))
    return JSONResponse({"room_url": room_url, "token": user_token, "session_id": session_id})
```

`session_id` is generated server-side and returned to the browser so it can subscribe to the right Firebase path without any additional API call.

---

### Daily.co room helper (`backend/api/daily.py`)

Unchanged from Example 02. See that branch's walkthrough.

---

### React frontend

```
ObserversUI.tsx  state machine
      │
      ├── idle     →  "Start Bot" button
      ├── loading  →  POST /api/transcript-bot/start in flight
      ├── active   →  Daily iframe + "Stop Bot" button
      │               Firebase subscription active
      └── error    →  error message + "Retry" button

TranscriptPanel  (exported from ObserversUI.tsx, rendered in App.tsx sidebar)
      │  onValue(sessions/{session_id}/messages)
      ├── role=user       → gray label "You"
      ├── role=assistant  → violet label "Bot"
      └── role=tool       → amber label "Tool Call" + monospace text

App.tsx  (no router — composes layout directly)
      ├── <TranscriptPanel messages={messages} />   ← left sidebar
      └── <main><ObserversUI onMessages={setMessages} /></main>
```

```ts
// backendClient.ts
startTranscriptBot()   // POST /api/transcript-bot/start  → { room_url, token, session_id }
stopTranscriptBot()    // POST /api/transcript-bot/stop?room_url=...
```

```tsx
// ObserversUI.tsx — Firebase subscription
useEffect(() => {
  if (!session) return;
  const messagesRef = ref(database, `sessions/${session.session_id}/messages`);
  const handleSnapshot = (snapshot: DataSnapshot) => {
    const data = snapshot.val();
    const parsed: Message[] = Object.values(data ?? {}) as Message[];
    parsed.sort((a, b) => a.ts - b.ts);
    onMessages(parsed);
  };
  onValue(messagesRef, handleSnapshot);
  return () => off(messagesRef, "value", handleSnapshot);
}, [session]);
```

The browser subscribes to Firebase via `onValue` — a persistent WebSocket connection to the Realtime Database that delivers every new message instantly. No polling needed.

---

### What's different from Example 02

| | Example 02 | Example 03 |
|---|---|---|
| Pipeline stages | Same | Same (unchanged) |
| `PipelineTask` | `observers=[]` (default) | `observers=[FirebaseTranscriptObserver]` |
| Tool functions | Direct registration | Wrapped to also push to Firebase |
| External services | Google Calendar | Google Calendar + Firebase Realtime DB |
| New env vars | — | `FIREBASE_SERVICE_ACCOUNT`, `VITE_FIREBASE_DATABASE_URL` |
| `/start` response | `{ room_url, token }` | `{ room_url, token, session_id }` |
| New backend file | — | `backend/api/firebase_observer.py` |
| UI addition | — | Live transcript sidebar (user / bot / tool entries) |

Adding an observer is purely additive — pass it to `PipelineTask`. The pipeline stages do not change.

---

### Key files

| File | Purpose |
|------|---------|
| `backend/main.py` | FastAPI server — lifespan, `/api/transcript-bot/start` + `/stop` routes, `run_bot` pipeline |
| `backend/api/firebase_observer.py` | `FirebaseTranscriptObserver`, `init_firebase`, `get_session_ref` |
| `backend/api/google_calendar.py` | `get_upcoming_events`, `create_event` handlers and `CALENDAR_TOOLS` schema |
| `backend/api/daily.py` | Daily.co room/token creation and room deletion |
| `web-app/src/api/backendClient.ts` | `startTranscriptBot` / `stopTranscriptBot` HTTP calls |
| `web-app/src/components/ObserversUI.tsx` | Bot controls, Daily iframe, Firebase subscription + `TranscriptPanel` export |
| `web-app/src/App.tsx` | Composes `TranscriptPanel` sidebar + `ObserversUI` main content — no router |
| `.env.example` | Template for all required env vars |
