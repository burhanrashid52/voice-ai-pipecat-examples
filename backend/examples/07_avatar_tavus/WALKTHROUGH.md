# Example 07 — Human Avatar with Tavus CVI: Walkthrough

> **Video:** [37:58 — Example 7: Adding Human Avatars — Tavus](https://www.youtube.com/watch?v=9lKkAXTh2vs&t=2278s)

## What This Example Shows

All previous examples used voice only. Here we add a **synchronized video avatar** using [Tavus CVI](https://platform.tavus.io). The user sees a realistic talking face that responds to their voice in real time.

Two approaches are shown:

- **Part A — Easy path:** Embed the Tavus `conversation_url` in an `<iframe>`. Minimal frontend code; Tavus handles WebRTC, video rendering, and UI entirely inside the iframe.
- **Part B — Custom WebRTC:** Use `@daily-co/daily-js` to join the same Daily.co room programmatically. Subscribe to the avatar's video track and render it in a plain `<video>` element — no Tavus chrome, full UI control.

The Pipecat pipeline (backend) is identical for both parts.

---

## How TavusTransport Works

1. Backend calls Tavus API (`POST /v2/conversations`) → Tavus creates a conversation room and returns a `conversation_url` (a `tavus.daily.co/…` Daily.co room).
2. `TavusTransport` (inside Pipecat) joins that room as the bot.
3. The user joins the same room — they see the avatar and speak to it directly.
4. TTS audio flows through the pipeline to `TavusTransport.output()` → Tavus lip-syncs the avatar to it.

---

## Architecture (Part A — iframe)

```
┌─────────────────────────────────────────────────────────────┐
│  User's browser                                             │
│  <iframe src={conversation_url}> → Tavus conversation room  │
└──────────────┬──────────────────────────────────────────────┘
               │ audio in / video out (WebRTC inside iframe)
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

## Architecture (Part B — Custom WebRTC via daily-js)

```
┌────────────────────────────────────────────────────────────────────┐
│  User's browser                                                    │
│                                                                    │
│  DailyIframe.createCallObject()   ← headless Daily call object     │
│    .join({ url: conversation_url })                                │
│       ↓ SDP offer/answer, ICE candidates (handled by daily-js)     │
│  "track-started" event → MediaStreamTrack (avatar video)           │
│    videoRef.current.srcObject = new MediaStream([track])           │
│  <video ref={videoRef} autoPlay />   ← raw avatar video            │
└──────────────┬─────────────────────────────────────────────────────┘
               │ audio in / video out (WebRTC via daily-js)
               ▼
┌────────────────────────────────────────────────────────────────────┐
│  Tavus Daily.co room (tavus.daily.co/…)                            │
│  - Same room as Part A, joined programmatically instead of iframe  │
└────────────────────────────────────────────────────────────────────┘
               │
               ▼
┌────────────────────────────────────────────────────────────────────┐
│  bot.py  (same Pipecat pipeline as Part A)                         │
└────────────────────────────────────────────────────────────────────┘
```

**What "custom WebRTC" means here:**
Tavus uses Daily.co as its WebRTC provider. `daily-js` exposes the underlying WebRTC lifecycle (SDP negotiation, ICE candidate exchange, track subscription) as JavaScript events, giving you programmatic control rather than handing it to an opaque iframe.

---

## Key Code: One Transport Swap (backend)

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

## Key Code: Part B — Subscribing to the Avatar Video Track

```typescript
// Create a headless Daily call object (no iframe)
const call = DailyIframe.createCallObject({
  audioSource: true,   // capture local mic
  videoSource: false,  // we don't send local video
});

// Join the Tavus Daily.co room (the conversation_url from the API)
await call.join({ url: session.conversation_url });

// When the avatar's video track becomes active, attach it to a <video> element
call.on("track-started", ({ participant, track }) => {
  if (participant?.local || track.kind !== "video") return;
  videoRef.current.srcObject = new MediaStream([track]);
});
```

The `conversation_url` is a public `tavus.daily.co/…` room that can be joined without a meeting token (Tavus sets up the room to allow unauthenticated participants).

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

No `DAILY_API_KEY` needed — the Tavus conversation room is on Tavus's Daily.co domain.

---

## What to Try

### Part A — iframe

1. Add `TAVUS_API_KEY` and `TAVUS_REPLICA_ID` to your `.env`.
2. Click "Part A — Easy (iframe)" tab in the web app.
3. Click "Start Avatar".
4. Wait ~5–10 seconds for the avatar to appear in the iframe.
5. Speak — the avatar will respond with synchronized video and voice.

### Part B — Custom WebRTC

1. Same `.env` requirements as Part A.
2. Click "Part B — Custom WebRTC" tab.
3. Click "Start Avatar (Custom WebRTC)".
4. Watch the connection info strip — it logs each WebRTC lifecycle step:
   - "Creating Daily.co peer connection…"
   - "Joining Daily.co room — exchanging SDP…"
   - "Joined — waiting for avatar participant…"
   - "Avatar video track active — rendering stream"
5. The avatar video appears in the `<video>` element (no Tavus UI chrome).
6. Speak — same avatar, same voice, fully custom UI.
