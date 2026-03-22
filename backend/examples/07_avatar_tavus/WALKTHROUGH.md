# Example 07 — Human Avatar with Tavus CVI: Walkthrough

## What This Example Shows

All previous examples used voice only. Here we add a **synchronized video avatar** using [Tavus CVI](https://platform.tavus.io). The user sees a realistic talking face that responds to their voice in real time.

The key point: `TavusTransport` replaces `DailyTransport` entirely. No Daily room is needed — Tavus manages the conversation room internally, and the user opens the Tavus conversation URL directly in their browser.

---

## How TavusTransport Works

1. Backend calls Tavus API (`POST /v2/conversations`) → Tavus creates a conversation room and returns a `conversation_url`.
2. `TavusTransport` (inside Pipecat) joins that room as the bot.
3. The user opens `conversation_url` in their browser — they see the avatar and speak to it directly.
4. TTS audio flows through the pipeline to `TavusTransport.output()` → Tavus lip-syncs the avatar to it.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│  User's browser                                             │
│  Opens conversation_url → Tavus conversation room           │
└──────────────┬──────────────────────────────────────────────┘
               │ audio in / video out
               ▼
┌─────────────────────────────────────────────────────────────┐
│  bot.py  (Pipecat pipeline)                                 │
│                                                             │
│  TavusTransport.input()    ← user's voice                   │
│       │                                                     │
│       ▼                                                     │
│  OpenAI STT (Whisper)                                       │
│       │                                                     │
│       ▼                                                     │
│  OpenAI LLM (GPT-4o)                                        │
│       │                                                     │
│       ▼                                                     │
│  Cartesia TTS                                               │
│       │                                                     │
│       ▼                                                     │
│  TavusTransport.output()   → audio to Tavus for lip-sync    │
│                                                             │
└─────────────────────────────────────────────────────────────┘
               │ avatar video + audio
               ▼
┌─────────────────────────────────────────────────────────────┐
│  Tavus CVI (cloud)                                          │
│  - Renders avatar video synchronized to TTS audio           │
│  - Streams it back to the user's browser                    │
└─────────────────────────────────────────────────────────────┘
```

---

## Key Code: One Transport Swap

Compare Example 01 pipeline vs Example 07:

**Example 01 (voice only, Daily.co):**
```python
transport = DailyTransport(room_url, token, "Bot", DailyParams(...))

Pipeline([
    transport.input(),
    stt,
    context_aggregator.user(),
    llm,
    tts,
    transport.output(),
    context_aggregator.assistant(),
])
```

**Example 07 (video avatar, Tavus):**
```python
transport = TavusTransport(
    bot_name="PipecatBot",
    api_key=os.environ["TAVUS_API_KEY"],
    replica_id=os.environ["TAVUS_REPLICA_ID"],
    session=session,
    params=TavusParams(audio_in_enabled=True, audio_out_enabled=True),
)

Pipeline([
    transport.input(),
    stt,
    context_aggregator.user(),
    llm,
    tts,
    transport.output(),   # ← same structure, just TavusTransport
    context_aggregator.assistant(),
])
```

The pipeline structure is identical. Swapping `DailyTransport` for `TavusTransport` is all it takes to get a video avatar.

---

## `TAVUS_PERSONA_ID`

```python
transport = TavusTransport(
    ...
    persona_id=os.environ.get("TAVUS_PERSONA_ID", "pipecat-stream"),
)
```

The special persona ID `"pipecat-stream"` tells Tavus to lip-sync to the audio stream coming from Pipecat rather than generating its own voice. This is what allows Cartesia TTS to be the voice while Tavus provides the face.

Set `TAVUS_PERSONA_ID` in your `.env` to a custom persona from the Tavus dashboard if you want Tavus to handle the voice itself instead.

---

## Environment Variables

| Variable | Purpose |
|----------|---------|
| `TAVUS_API_KEY` | Tavus API key — [platform.tavus.io](https://platform.tavus.io) → API Keys |
| `TAVUS_REPLICA_ID` | ID of the Tavus replica (the face) — Tavus Dashboard → Replicas |
| `TAVUS_PERSONA_ID` | Persona ID — defaults to `"pipecat-stream"` (lip-sync to Pipecat TTS); set to a custom persona from the Tavus dashboard to use Tavus's own voice |
| `OPENAI_API_KEY` | OpenAI STT + LLM |
| `CARTESIA_API_KEY` | Cartesia TTS |

No `DAILY_API_KEY` needed for this example.

---

## What to Try

1. Add `TAVUS_API_KEY` and `TAVUS_REPLICA_ID` to your `.env`.
2. Click "Start Avatar" in the web app.
3. Click "Open Avatar Conversation" — this opens the Tavus conversation in a new tab.
4. Wait ~5–10 seconds for the avatar to appear.
5. Speak — the avatar will respond with synchronized video and voice.
