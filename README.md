# Voice AI with Pipecat — Example Series

A progressive collection of voice AI examples built with [Pipecat](https://github.com/pipecat-ai/pipecat), demonstrating real-world features from a basic voice bot all the way to talking video avatars.

[![How to Build an AI Voice Agent Using Pipecat](https://img.youtube.com/vi/9lKkAXTh2vs/maxresdefault.jpg)](https://www.youtube.com/watch?v=9lKkAXTh2vs)

**Want to try a specific feature?** Each example also lives on its own branch with a self-contained setup — including a full walkthrough, use case diagram, infrastructure overview, and pipeline explanation. Check out the one you want and follow its README directly:

1. [`Basic Daily.co Bot`](../../tree/example-01-daily)
2. [`Tool Calling: Google Calendar`](../../tree/example-02-google-calendar)
3. [`Observers: Live Transcript via Firebase`](../../tree/example-03-firebase)
4. [`WebSocket Transport + Flutter Mobile`](../../tree/example-04-websocket-flutter)
5. [`Twilio Phone Call`](../../tree/example-05-twilio)
6. [`Recall.ai: Meeting Bot`](../../tree/example-06-recall)
7. [`Talking Avatar: Tavus CVI (iframe)`](../../tree/example-07-tavus-iframe)
8. [`Talking Avatar: Tavus CVI (Custom WebRTC)`](../../tree/example-08-tavus-webrtc)

You can also find more Pipecat examples in the [official Pipecat examples repository](https://github.com/pipecat-ai/pipecat/tree/main/examples).

---

## How the App Is Structured

All examples run inside a single unified app. The backend is a single FastAPI server (`backend/app.py`) that dynamically loads each example as a module. The web app is a React frontend with a sidebar for switching between examples.

```
voice-ai-pipecat-examples/
├── backend/
│   ├── app.py                          # FastAPI server — loads all example routers
│   ├── requirements.txt
│   ├── examples/
│   │   ├── 01_basic_daily/
│   │   │   ├── bot.py                  # Pipecat pipeline
│   │   │   └── router.py              # FastAPI routes for this example
│   │   ├── 02_tool_chain/
│   │   │   ├── bot.py
│   │   │   └── router.py
│   │   ├── 03_observers_ui/
│   │   │   ├── bot.py
│   │   │   └── router.py
│   │   ├── 04_websocket_flutter/
│   │   │   ├── bot.py
│   │   │   └── router.py
│   │   ├── 05_twilio_phone/
│   │   │   ├── bot.py
│   │   │   └── router.py
│   │   ├── 06_recall_meeting/
│   │   │   ├── bot.py
│   │   │   └── router.py
│   │   ├── 07_avatar_tavus/
│   │   │   ├── bot.py
│   │   │   └── router.py
│   │   └── 08_avatar_tavus_webrtc/
│   │       ├── bot.py
│   │       └── router.py
│   ├── api/                            # Shared service helpers (Daily, Twilio, Recall, Tavus)
│   ├── tools/                          # Shared LLM tool definitions (Google Calendar)
│   └── observers/                      # Shared pipeline observers (Firebase transcript)
├── web-app/                            # React + TypeScript frontend
│   └── src/
│       ├── App.tsx                     # Sidebar nav + route per example
│       ├── api/backendClient.ts
│       └── components/                 # One component per example
├── mobile-app/                         # Flutter app (used by Example 04)
├── .env.example
└── README.md
```

Each example folder under `backend/examples/` contains a `bot.py` (the Pipecat pipeline) and a `router.py` (its FastAPI routes). `app.py` loads them all at startup and registers their routes. On the frontend, the sidebar in `App.tsx` lists all eight examples; selecting one renders its component in the main area.

---

## Get Started

### 1. Clone and configure environment

```bash
git clone <repo-url>
cd voice-ai-pipecat-examples
cp .env.example .env
# Fill in your API keys in .env
```

### 2. Backend

```bash
cd backend
python3.12 -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app:app --port 7860 --reload
```

### 3. Web app

```bash
cd web-app
npm install
npm run dev
```

Open [http://localhost:5173](http://localhost:5173) — use the sidebar to switch between examples.

> **Note:** Each example requires its own set of API keys. See the per-example branch README linked below for exactly which keys are needed and how to get them.

---

## Examples

### Example 01 — Basic Daily.co Bot

> Branch: [`example-01-daily`](../../tree/example-01-daily) · [▶ Watch on YouTube](https://www.youtube.com/watch?v=9lKkAXTh2vs&t=194s)

The foundation of the series. A minimal Pipecat voice pipeline using Daily.co for WebRTC transport, OpenAI Whisper for STT, GPT-4o as the LLM, and Cartesia for TTS — under 30 lines of pipeline code.

---

### Example 02 — Tool Calling: Google Calendar

> Branch: [`example-02-google-calendar`](../../tree/example-02-google-calendar) · [▶ Watch on YouTube](https://www.youtube.com/watch?v=9lKkAXTh2vs&t=526s)

Adds **function calling** so the bot can read and create Google Calendar events by voice. Introduces the Pipecat tool/function pattern and Google Calendar service account setup.

---

### Example 03 — Observers: Live Transcript via Firebase

> Branch: [`example-03-firebase`](../../tree/example-03-firebase) · [▶ Watch on YouTube](https://www.youtube.com/watch?v=9lKkAXTh2vs&t=805s)

Adds a **pipeline observer** that captures every user utterance, bot reply, and tool call result and pushes them in real time to Firebase Realtime Database. The web app shows a live transcript panel alongside the voice session.

---

### Example 04 — WebSocket Transport + Flutter

> Branch: [`example-04-websocket-flutter`](../../tree/example-04-websocket-flutter) · [▶ Watch on YouTube](https://www.youtube.com/watch?v=9lKkAXTh2vs&t=1108s)

Replaces Daily.co with a **raw WebSocket transport**. The bot runs as an always-on server process. A **Flutter mobile app** connects directly over WebSocket using Pipecat's Protobuf frame serializer — microphone audio in, speaker audio out. Transcript streams to Firebase.

---

### Example 05 — Twilio Phone Call

> Branch: [`example-05-twilio`](../../tree/example-05-twilio) · [▶ Watch on YouTube](https://www.youtube.com/watch?v=9lKkAXTh2vs&t=1462s)

No browser, no app — the bot works over a **regular phone call**. The backend places an outbound Twilio call; when the callee picks up, Twilio opens a Media Streams WebSocket and Pipecat processes audio in both directions. Requires a publicly reachable server URL (ngrok works locally).

---

### Example 06 — Recall.ai: Meeting Bot

> Branch: [`example-06-recall`](../../tree/example-06-recall) · [▶ Watch on YouTube](https://www.youtube.com/watch?v=9lKkAXTh2vs&t=1892s)

Sends the bot into any **Zoom, Google Meet, or Microsoft Teams** call via [Recall.ai](https://recall.ai). Recall streams the meeting's mixed audio to a FastAPI WebSocket endpoint. A custom `RecallFrameSerializer` bridges Recall's audio format into Pipecat's frame system.

---

### Example 07 — Talking Avatar: Tavus CVI (iframe)

> Branch: [`example-07-tavus-iframe`](../../tree/example-07-tavus-iframe) · [▶ Watch on YouTube](https://www.youtube.com/watch?v=9lKkAXTh2vs&t=2278s)

Adds a **talking video avatar** powered by [Tavus CVI](https://tavus.io). The backend uses `TavusTransport` — Tavus manages the conversation room internally and returns a `conversation_url`. The browser embeds it in an `<iframe>` for a full Tavus-hosted avatar experience with no Daily.co setup needed.

---

### Example 08 — Talking Avatar: Tavus CVI (Custom WebRTC)

> Branch: [`example-08-tavus-webrtc`](../../tree/example-08-tavus-webrtc) · [▶ Watch on YouTube](https://www.youtube.com/watch?v=9lKkAXTh2vs&t=2449s)

Same pipeline as Example 07. The frontend instead uses **`@daily-co/daily-js`** to join the underlying Daily.co room programmatically and renders the avatar's video track in a plain `<video>` element — full UI control, no iframe sandbox restrictions.
