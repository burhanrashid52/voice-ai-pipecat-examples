# Example 04 — WebSocket Transport: Flutter App

> **Video:** [18:28 — Example 4: Custom WebSockets for Mobile Apps (Flutter)](https://www.youtube.com/watch?v=9lKkAXTh2vs&t=1108s)

## What's new vs Example 03

| Area | Examples 01–03 | Example 04 |
|------|---------------|------------|
| Transport | `DailyTransport` (Daily.co WebRTC) | `WebsocketServerTransport` (raw WebSocket) |
| Client | Daily.co iframe in browser | Flutter mobile app (or any WebSocket client) |
| Audio in | Daily captures mic via WebRTC | Flutter streams raw PCM over WebSocket |
| Audio out | Daily plays audio via WebRTC | Flutter receives audio frames, plays on device |
| Transcript | Firebase (same as Ex 03) | Firebase (same as Ex 03) |
| New API keys | None | None |

The key message: **swapping transport is a one-line change** — everything else (STT, LLM, TTS, Firebase observer) stays identical.

---

## Big picture

```
Flutter app                    Backend bot.py
──────────────────             ──────────────────────────────────────────────
[Mic audio (PCM)]  ──ws──▶  [WebsocketServerTransport.input()]
                                     ↓
                              [OpenAI STT (Whisper)]
                                     ↓
                              [OpenAILLMContext aggregator]
                                     ↓
                              [OpenAI LLM (GPT-4o)]
                                     ↓
                              [Cartesia TTS]
                                     ↓
[Speaker audio]    ◀──ws──  [WebsocketServerTransport.output()]
                                     ↓
                              [FirebaseTranscriptObserver]
                                     ↓
                         Firebase Realtime DB → Web / Flutter transcript panel
```

---

## Backend: bot.py

### Transport swap

```python
# Example 01–03 (Daily.co)
transport = DailyTransport(room_url, token, "DemoBot", DailyParams(...))

# Example 04 (raw WebSocket)
transport = WebsocketServerTransport(
    host="0.0.0.0",
    port=8765,
    params=WebsocketServerParams(
        audio_in_enabled=True,
        audio_out_enabled=True,
        add_wav_header=True,          # wrap outgoing audio in WAV headers
        vad_enabled=True,
        vad_analyzer=SileroVADAnalyzer(params=VADParams(stop_secs=0.8)),
        serializer=ProtobufFrameSerializer(),  # binary Protocol Buffer frames
    ),
)
```

`ProtobufFrameSerializer` is how Pipecat encodes frames over the wire — the Flutter app uses the same protobuf schema to encode audio it sends and to decode audio it receives.

### Events

| Event | Triggered when | Action |
|-------|---------------|--------|
| `on_client_connected` | Flutter connects | Queue greeting message |
| `on_client_disconnected` | Flutter disconnects | Mark Firebase session ended, cancel pipeline |

These replace Daily's `on_first_participant_joined` / `on_participant_left`.

### Pipeline

```python
pipeline = Pipeline([
    transport.input(),          # raw PCM frames from Flutter
    stt,                        # Whisper → TranscriptionFrame
    context_aggregator.user(),  # accumulate user turn
    llm,                        # GPT-4o → LLMTextFrame stream
    tts,                        # Cartesia → OutputAudioRawFrame
    transport.output(),         # send WAV-wrapped audio to Flutter
    context_aggregator.assistant(),
])
```

Identical structure to Example 01. The only difference is what `transport` is.

---

## Backend: app.py

`/api/05/start` does **not** create a Daily room. Instead:

1. Generates a `session_id` (UUID hex) for Firebase
2. Picks a port (`8765 + number of active sessions`)
3. Spawns `bot.py --host 0.0.0.0 -p <port> -s <session_id>`
4. Returns `{ ws_url, session_id, session_key }`

`/api/05/stop` terminates the subprocess by `session_key`.

Each bot process owns its own WebSocket server port, so multiple concurrent sessions don't conflict.

---

## Flutter app

The Flutter app handles both directions over a single WebSocket connection:

### Outgoing audio (mic → server)

1. Capture raw PCM from the device microphone
2. Encode each chunk as a Pipecat `InputAudioRawFrame` protobuf message
3. Send it over the WebSocket

While the user is speaking, animate an **outgoing waveform** (pulse/bar animation driven by audio amplitude).

### Incoming audio (server → speaker)

1. Receive binary WebSocket messages
2. Decode as Pipecat `OutputAudioRawFrame` protobuf messages (WAV-wrapped)
3. Play the audio on the device speaker

While the bot is responding, animate an **incoming waveform**.

### Live transcript

Subscribe to `sessions/<session_id>/messages` in Firebase Realtime DB — same listener as the web app in Example 03.

---

---

## Protobuf wire format

Pipecat uses Protocol Buffers for efficient binary serialization over WebSocket.
The proto schema lives in:
```
pipecat/frames/protobufs/frames.proto
```

Both the Python backend (`ProtobufFrameSerializer`) and the Flutter client (`pipecat_client` package or hand-rolled proto) use the same schema to encode/decode frames.

Key frame types on the wire:

| Direction | Frame type | Content |
|-----------|-----------|---------|
| Client → Server | `InputAudioRawFrame` | Raw PCM audio bytes |
| Server → Client | `OutputAudioRawFrame` | WAV-wrapped audio bytes |
| Server → Client | `TranscriptionFrame` | STT transcript text |

---

## Why no Daily key?

That's the whole point. Daily.co is convenient for WebRTC — it handles NAT traversal, browser mic access, echo cancellation, and provides a pre-built UI. But you don't need it. Pipecat's `WebsocketServerTransport` gives you full control over the connection, making it ideal for:

- Mobile apps (Flutter, React Native)
- Embedded devices
- Custom clients where you don't want a browser or an external SaaS dependency

---

## Key files

| File | Purpose |
|------|---------|
| `backend/examples/05_websocket_flutter/bot.py` | WebSocket bot — transport swap + Firebase observer |
| `backend/app.py` | Always-on WebSocket bot lifecycle |
| `web-app/src/components/WebSocketFlutter.tsx` | Web UI — shows ws_url, session_id, transcript |
| `web-app/src/api/backendClient.ts` | WebSocket bot info + restart API calls |
| `mobile-app/` | Flutter app — mic capture, WebSocket audio, waveform animations |
