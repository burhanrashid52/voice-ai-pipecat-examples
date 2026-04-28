# Example 01: Basic Daily.co Bot — Walkthrough

> **Video:** [3:14 — Example 1: Daily.co Agent](https://www.youtube.com/watch?v=9lKkAXTh2vs&t=194s)

This document explains how all the pieces connect together in a working Pipecat voice bot.

---

## The Big Picture

When a user clicks **Start Bot** in the web app, this is what happens end-to-end:

```
Browser (React)
    │  POST /api/01/start
    ▼
FastAPI (app.py)
    │  Creates a Daily room via Daily REST API
    │  Mints two tokens: one for the bot, one for the user
    │  Spawns bot.py as a subprocess (passing room URL + bot token)
    │  Returns { room_url, user_token } to the browser
    ▼
Browser
    │  Embeds Daily room URL in an <iframe>
    │  User clicks "Join" in the Daily UI, microphone opens
    ▼
Daily.co (WebRTC)
    │  User's audio is streamed into the room
    ▼
bot.py (Pipecat pipeline — running as a subprocess)
    │  DailyTransport receives the audio frames
    │  → OpenAI Whisper STT transcribes speech to text
    │  → OpenAI GPT-4o generates a reply
    │  → Cartesia TTS converts the reply to audio
    │  → DailyTransport sends the audio back into the Daily room
    ▼
Daily.co
    │  Plays bot's audio in the room
    ▼
Browser (user hears the response)
```

---

## The Pipecat Pipeline

The core of the bot is this single pipeline in [`bot.py`](bot.py#L62):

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

Frames flow left to right. Each processor receives frames from the one before it and emits frames to the one after it.

### What each piece does

| Step | Component | Code | What it does |
|------|-----------|------|--------------|
| 1 | `DailyTransport.input()` | [`bot.py:27`](bot.py#L27) | Receives raw audio frames from the Daily WebRTC room. VAD is enabled here via `SileroVADAnalyzer` — it detects when the user starts and stops speaking. |
| 2 | `OpenAISTTService` | [`bot.py:39`](bot.py#L39) | Sends audio frames to OpenAI Whisper. When speech ends (detected by VAD), emits a `TranscriptionFrame` containing the text. |
| 3 | `context_aggregator.user()` | [`bot.py:60`](bot.py#L60) | Accumulates transcription frames and adds the completed user message to the `OpenAILLMContext` object (the conversation history). |
| 4 | `OpenAILLMService` | [`bot.py:41`](bot.py#L41) | Sends the full context to GPT-4o. Streams the reply back as `TextFrame` chunks. |
| 5 | `CartesiaTTSService` | [`bot.py:43`](bot.py#L43) | Receives text chunks and streams them to Cartesia over a WebSocket. Emits `AudioRawFrame` chunks as they come back. |
| 6 | `DailyTransport.output()` | [`bot.py:27`](bot.py#L27) | Takes audio frames and plays them into the Daily room so the user can hear them. |
| 7 | `context_aggregator.assistant()` | [`bot.py:60`](bot.py#L60) | Collects the full LLM reply and saves it to the context, so the next turn has the full conversation history. |

---

## VAD — How the Bot Knows When You Stop Talking

[`bot.py:31`](bot.py#L31) — `SileroVADAnalyzer` runs a lightweight ML model (ONNX) on every incoming audio chunk to detect whether a human voice is present.

- **While you're speaking:** audio frames are buffered.
- **When silence is detected** (after ~0.5s): the buffered audio is flushed to the STT service.

```python
DailyParams(
    audio_in_enabled=True,
    audio_out_enabled=True,
    vad_enabled=True,
    vad_analyzer=SileroVADAnalyzer(),
)
```

Without VAD, the bot would try to transcribe a continuous stream and never know when to respond.

---

## Context — How the Bot Remembers the Conversation

[`bot.py:50`](bot.py#L50) — `OpenAILLMContext` holds the full message history as a list of `{"role": ..., "content": ...}` dicts — the same format OpenAI's Chat API expects.

```python
messages = [
    {"role": "system", "content": "You are a friendly voice assistant..."},
]
context = OpenAILLMContext(messages)
context_aggregator = llm.create_context_aggregator(context)
```

- `context_aggregator.user()` appends each user turn to `messages`.
- `context_aggregator.assistant()` appends each bot reply to `messages`.
- On every new turn, the full `messages` list is sent to the LLM — that's how multi-turn conversation works.

---

## The First Greeting

[`bot.py:76`](bot.py#L76) — When the first participant joins the Daily room, the bot proactively greets them:

```python
@transport.event_handler("on_first_participant_joined")
async def on_first_participant_joined(transport, participant):
    await transport.capture_participant_transcription(participant["id"])
    messages.append({"role": "user", "content": "Please greet the user warmly."})
    await task.queue_frames([LLMMessagesFrame(messages)])
```

- `capture_participant_transcription` tells Daily to start sending the participant's audio into the pipeline.
- An artificial `"user"` message is injected so the LLM knows to produce a greeting.
- `LLMMessagesFrame` queues the context for immediate LLM processing, without waiting for the user to speak.

---

## The FastAPI Server

[`../../app.py:49`](../../app.py#L49) — `app.py` does three things:

1. **Creates a Daily room** via [`DailyRESTHelper.create_room()`](../../app.py#L53) — calls the Daily REST API and returns a room URL.
2. **Mints tokens** — [`one owner token for the bot`](../../app.py#L59), [`one participant token for the user`](../../app.py#L60) (sent to the browser).
3. **Spawns `bot.py`** as a subprocess — [`app.py:69`](../../app.py#L69).

```python
proc = subprocess.Popen(
    [sys.executable, bot_script, "-u", room.url, "-t", bot_token],
    cwd=os.path.dirname(__file__),
)
```

The bot runs independently. The FastAPI server just tracks the subprocess so it can terminate it when `POST /api/01/stop` is called.

---

## Data Flow Diagram

```
┌─────────────────────────────────────────────────────────────────────┐
│ Browser                                                             │
│  React app  ──POST /api/01/start──▶  FastAPI (app.py)              │
│                                          │                          │
│                                          │ DailyRESTHelper          │
│                                          │  .create_room()          │
│                                          │  .get_token()            │
│                                          │                          │
│                                          │ subprocess.Popen(bot.py) │
│                                          │                          │
│  { room_url, token } ◀───────────────────┘                         │
│       │                                                             │
│  <iframe src=room_url?t=token>                                      │
└─────────────────┬───────────────────────────────────────────────────┘
                  │ WebRTC (Daily.co)
                  │ audio in/out
┌─────────────────▼───────────────────────────────────────────────────┐
│ bot.py (subprocess)                                                 │
│                                                                     │
│  DailyTransport.input()                                             │
│       │ AudioRawFrame (chunks)                                      │
│  SileroVAD detects end of speech                                    │
│       │                                                             │
│  OpenAISTTService                                                   │
│       │ TranscriptionFrame("What's the weather like?")              │
│  context_aggregator.user()                                          │
│       │ OpenAILLMContextFrame (full message history)                │
│  OpenAILLMService (GPT-4o)                                          │
│       │ TextFrame("The weather in...") × N chunks                   │
│  CartesiaTTSService                                                 │
│       │ AudioRawFrame (audio chunks)                                │
│  DailyTransport.output()                                            │
│       │ audio streamed back into Daily room                         │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Key Files

| File | Purpose |
|------|---------|
| [`backend/app.py`](../../app.py) | FastAPI server — room creation, token minting, subprocess management |
| [`backend/examples/01_basic_daily/bot.py`](bot.py) | Pipecat pipeline — the actual voice bot |
| [`web-app/src/api/backendClient.ts`](../../../web-app/src/api/backendClient.ts) | HTTP calls to start/stop the bot |
| [`web-app/src/components/DailyRoom.tsx`](../../../web-app/src/components/DailyRoom.tsx) | React UI — Start/Stop controls, Daily iframe |
| [`.env.example`](../../../.env.example) | Template for all required API keys |
