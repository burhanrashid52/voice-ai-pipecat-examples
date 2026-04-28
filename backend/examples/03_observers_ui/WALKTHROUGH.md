# Example 03 — Observers + Firebase Realtime: End-to-End Walkthrough

> **Video:** [13:25 — Example 3: Real-time Updates — Observers and Firebase](https://www.youtube.com/watch?v=9lKkAXTh2vs&t=805s)

This example shows how to tap into every frame flowing through a Pipecat
pipeline without modifying the pipeline itself. We use a custom **observer**
to capture user transcriptions and bot replies, then push them to **Firebase
Realtime Database**. The React frontend listens to Firebase and renders a live
transcript that updates as the bot speaks — word-by-word as the LLM streams.

---

## Prerequisites

Requires all keys from Examples 01–02, plus three new Firebase items:

| Variable | How to get it |
|---|---|
| `FIREBASE_SERVICE_ACCOUNT` | Firebase Console → Project Settings → Service Accounts → Generate new private key. Paste the entire JSON as a single-line string. |
| `FIREBASE_DATABASE_URL` | Firebase Console → Realtime Database → Create Database → copy the URL (e.g. `https://your-project-default-rtdb.firebaseio.com`). |

The React app only needs `VITE_FIREBASE_DATABASE_URL` — it's the same URL as `FIREBASE_DATABASE_URL`, just prefixed with `VITE_` so Vite exposes it to the browser bundle. No other Firebase config values are needed for Realtime DB reads.

---

## Architecture

```
Daily.co WebRTC
      │
      ▼
┌─────────────────────────────────────────────────┐
│  Pipecat Pipeline                               │
│                                                 │
│  transport.input()                              │
│       │                                         │
│      STT (Whisper) ──► TranscriptionFrame       │
│       │                        │                │
│  context_aggregator.user()     │                │
│       │                        │                │
│      LLM (GPT-4o) ──► LLMFullResponseStartFrame │
│       │               LLMTextFrame × N          │
│       │               LLMFullResponseEndFrame   │
│      TTS (Cartesia)            │                │
│       │                        │                │
│  transport.output()            │                │
│       │                        │                │
│  context_aggregator.assistant()│                │
│                                │                │
└────────────────────────────────┼────────────────┘
                                 │
                    FirebaseTranscriptObserver
                    (taps frames non-intrusively)
                                 │
                                 ▼
                    Firebase Realtime Database
                    sessions/{session_id}/messages/
                                 │
                                 ▼
                    React frontend (onValue listener)
                    → Live transcript panel
```

The observer sits **outside** the pipeline. It receives `FramePushed` events
for every frame that moves between processors — it can inspect them, write to
external systems, but it cannot modify or block frame flow.

---

## Key code: `bot.py`

### 1. The observer class

```python
class FirebaseTranscriptObserver(BaseObserver):
    async def on_push_frame(self, data: FramePushed):
        frame = data.frame

        # Capture the user's finalised utterance
        if isinstance(frame, TranscriptionFrame) and frame.finalized:
            self._write_message("user", frame.text.strip())

        # Accumulate LLM streaming tokens
        elif isinstance(frame, LLMFullResponseStartFrame):
            self._bot_text_buffer = []
        elif isinstance(frame, LLMTextFrame):
            self._bot_text_buffer.append(frame.text)

        # Write the full bot reply once streaming ends
        elif isinstance(frame, LLMFullResponseEndFrame):
            full_text = "".join(self._bot_text_buffer).strip()
            if full_text:
                self._write_message("assistant", full_text)

    def _write_message(self, role, text):
        self._session_ref.child("messages").push(
            {"role": role, "text": text, "ts": int(time.time() * 1000)}
        )
```

**Key points:**
- `TranscriptionFrame.finalized = True` means this is the committed utterance
  (not an interim partial transcript). Only finalised frames are written.
- `LLMTextFrame` carries one streaming token at a time. We buffer them and
  write one atomic message when `LLMFullResponseEndFrame` arrives.
- `_write_message` calls `firebase_admin.db.reference(...).push(...)`. This is
  a synchronous call on the Firebase Admin SDK — it's fast enough for this use
  case but could be moved to `asyncio.to_thread` for high-throughput scenarios.

### 2. Attaching the observer to the task

```python
observer = FirebaseTranscriptObserver(session_ref)

task = PipelineTask(
    pipeline,
    params=PipelineParams(allow_interruptions=True),
    observers=[observer],          # ← attach here
)
```

The `observers` list is the only change versus Example 01. The pipeline itself
is identical.

### 3. Session ID

Each bot subprocess receives a unique `session_id` (a UUID hex string) via
`-s`. This is the Firebase path key. The FastAPI server generates it, returns
it in the `/api/03/start` response, and the frontend uses it to subscribe to
the right Firebase path.

---

## Key code: `app.py`

```python
session_id = uuid.uuid4().hex

proc = subprocess.Popen(
    [sys.executable, bot_script, "-u", room.url, "-t", bot_token, "-s", session_id],
    ...
)

return JSONResponse({
    "room_url": room.url,
    "token": user_token,
    "session_id": session_id,   # returned to frontend
})
```

---

## Key code: `ObserversUI.tsx` (frontend)

```typescript
// Subscribe to Firebase when a session is active
useEffect(() => {
  if (!session) return;

  const app = getFirebaseApp();
  const database = getDatabase(app);
  const messagesRef = ref(database, `sessions/${session.session_id}/messages`);

  const handleSnapshot = (snapshot: DataSnapshot) => {
    const data = snapshot.val();
    if (!data) return;
    const parsed: Message[] = Object.values(data) as Message[];
    parsed.sort((a, b) => a.ts - b.ts);
    setMessages(parsed);
  };

  onValue(messagesRef, handleSnapshot);
  return () => off(messagesRef, "value", handleSnapshot);
}, [session]);
```

`onValue` opens a WebSocket to Firebase and fires `handleSnapshot` every time
any child is added under `messages/`. The component re-renders and the transcript
updates — typically within ~100 ms of the frame being pushed on the backend.

---

## Data flow (step by step)

1. User speaks in the Daily.co room.
2. `DailyTransport` receives audio frames and passes them to the STT processor.
3. OpenAI Whisper returns a `TranscriptionFrame` with `finalized=True`.
4. The observer's `on_push_frame` fires → writes `{role: "user", text: "..."}` to Firebase.
5. The LLM starts generating. Each streaming token arrives as an `LLMTextFrame`.
6. When the LLM finishes, `LLMFullResponseEndFrame` triggers the observer to write `{role: "assistant", text: "..."}` to Firebase.
7. Firebase pushes the update to all connected clients.
8. The React `onValue` listener fires → `setMessages(...)` → transcript re-renders.

---

## Firebase Realtime Database structure

```
sessions/
  {session_id}/
    status: "active" | "ended"
    messages/
      {auto_id}/
        role: "user" | "assistant"
        text: "What's the weather like?"
        ts: 1712345678000
      {auto_id}/
        role: "assistant"
        text: "I don't have access to live weather data..."
        ts: 1712345679500
```

Messages use Firebase's `.push()` which generates a time-ordered unique key.
The frontend sorts by `ts` to guarantee display order.

---

## Running the example

```bash
# Backend (from backend/)
uvicorn app:app --reload --port 7860

# Frontend (from web-app/)
npm run dev
```

Open `http://localhost:5173`, click **03 — Observers: Live Transcript**, start the bot, and speak. You'll see each utterance appear in the transcript panel below the video call as soon as it's processed.
