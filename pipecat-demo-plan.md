# Pipecat Feature Showcase — Demo Plan

## Overview

A progressive demo video project that starts simple and builds up complexity, showcasing Pipecat's key features. Each example builds on the previous one. A web dashboard (Python backend + frontend) lets the viewer switch between examples live.

---

## Project Structure

```
pipecate-demo-examples/
├── backend/                    # FastAPI server (shared across all examples)
│   ├── app.py                  # Main server with routes per example
│   ├── requirements.txt
│   └── examples/
│       ├── 01_basic_daily/
│       ├── 02_tool_chain/
│       ├── 03_observers_ui/
│       ├── 04_model_switching/
│       ├── 05_websocket_flutter/
│       ├── 06_recall_meeting/
│       ├── 07_avatar_tavus/
│       ├── 08_avatar_heygen/
│       └── 09_advanced/
├── shared/                     # Shared config across web & mobile
│   └── firebase_config.json    # Firebase project config (Realtime DB, etc.)
├── web-app/               # React web app
│   ├── package.json
│   ├── src/
│   │   ├── App.tsx
│   │   ├── components/
│   │   ├── services/           # Firebase, API clients (shared logic)
│   │   └── examples/           # Per-example UI (transcript, model picker, etc.)
│   └── public/
├── mobile-app/            # Flutter mobile app
│   ├── pubspec.yaml
│   ├── lib/
│   │   ├── main.dart
│   │   ├── proto/
│   │   │   └── frames.pb.dart      # Hand-written Pipecat protobuf encoder/decoder
│   │   ├── services/
│   │   │   ├── pipecat_websocket.dart  # WebSocket + audio I/O service
│   │   │   └── firebase_transcript.dart # Firebase Realtime DB listener
│   │   ├── screens/
│   │   │   ├── home_screen.dart    # Example list
│   │   │   └── websocket_screen.dart   # Example 05 UI
│   │   └── widgets/
│   │       └── waveform_widget.dart    # Animated bar waveform
│   ├── android/
│   └── ios/
├── .env.example
├── PLAN.md
└── README.md
```

---

## Examples (Sequential — Video Order)

### Example 01: Basic Daily.co Bot
**Goal:** Easiest possible start — a working voice bot in ~30 lines.

- Create a Pipecat pipeline with Daily transport
- Use OpenAI LLM + a TTS service (e.g. Cartesia or ElevenLabs)
- Join a Daily room, talk to the bot, get a voice reply
- **What we show:** Pipecat basics — pipeline, transport, STT/LLM/TTS

**Key code:**
```
Pipeline([transport.input(), stt, llm, tts, transport.output()])
```

**🔑 New keys to set up:**
| Key | Where to get it |
|-----|-----------------|
| `DAILY_API_KEY` | [Daily.co Dashboard](https://dashboard.daily.co) → Developers → API Keys |
| `OPENAI_API_KEY` | [OpenAI Platform](https://platform.openai.com/api-keys) → API Keys |
| `CARTESIA_API_KEY` (or `ELEVENLABS_API_KEY`) | [Cartesia Dashboard](https://play.cartesia.ai) or [ElevenLabs Dashboard](https://elevenlabs.io) → API Keys |

---

### Example 02: Tool Chain — Google Calendar
**Goal:** Make the Daily.co bot useful — add function calling so it can read/create calendar events.

- Build on Example 01's Daily.co bot
- Register tool functions on the LLM service (e.g. `get_upcoming_events`, `create_event`)
- Use Google Calendar API (service account or OAuth)
- User asks "What's on my calendar today?" — bot fetches and reads events
- User says "Schedule a meeting with John at 3pm" — bot creates it
- **What we show:** "Now that Daily.co works, let's make it actually useful" — Pipecat + LLM function calling

**🔑 New keys to set up:**
| Key | Where to get it |
|-----|-----------------|
| `GOOGLE_CALENDAR_CREDENTIALS` | [Google Cloud Console](https://console.cloud.google.com) → APIs & Services → Credentials → Create OAuth 2.0 Client ID (or Service Account key). Enable the Google Calendar API. |

*Reuses from Example 01:* `DAILY_API_KEY`, `OPENAI_API_KEY`, `CARTESIA_API_KEY`

---

### Example 03: Observers — Send Replies to UI via Firebase Realtime
**Goal:** Show pipeline observers pushing real-time data to the frontend using Firebase Realtime Database.

- Register an `LLMLogObserver` (or custom observer) on the pipeline
- On each `LLMTextFrame`, write the text chunk to Firebase Realtime Database
- Frontend listens to Firebase Realtime DB and renders a live transcript panel (user speech + bot reply)
- **What we show:** "Now let's see what's happening under the hood" — observers tap into frames, Firebase Realtime pushes updates instantly to any connected client

**🔑 New keys to set up:**
| Key | Where to get it |
|-----|-----------------|
| `FIREBASE_SERVICE_ACCOUNT` | [Firebase Console](https://console.firebase.google.com) → Project Settings → Service Accounts → Generate new private key |
| `FIREBASE_DATABASE_URL` | Firebase Console → Realtime Database → Create Database → copy the URL |
| `VITE_FIREBASE_DATABASE_URL` | Same URL as above — `VITE_` prefix exposes it to the React frontend |

*Reuses from earlier:* `DAILY_API_KEY`, `OPENAI_API_KEY`, `CARTESIA_API_KEY`

---

### Example 04: Switch Models Easily
**Goal:** Show how easy it is to swap LLM providers — select a model on the frontend, pass it as an API parameter, and Pipecat uses that model for the session.

- Add a dropdown on the frontend (e.g. OpenAI GPT-4o, Google Gemini, Anthropic Claude)
- On "Start Bot", send the selected model as a parameter to the backend API
- Backend instantiates the corresponding LLM service based on the parameter
- **What we show:** Pipecat is model-agnostic — switching providers is just a config change, not a code rewrite

**🔑 New keys to set up:**
| Key | Where to get it |
|-----|-----------------|
| `GOOGLE_API_KEY` (Gemini) | [Google AI Studio](https://aistudio.google.com/apikey) → Create API Key |
| `ANTHROPIC_API_KEY` | [Anthropic Console](https://console.anthropic.com) → API Keys |

*Reuses from earlier:* `DAILY_API_KEY`, `OPENAI_API_KEY`, `CARTESIA_API_KEY`, Firebase config

---

### Example 05: WebSocket Transport — Flutter App
**Goal:** Replace Daily with raw WebSocket transport; full bidirectional audio via WebSocket from a Flutter app.

- Use `WebSocketServerTransport` on the backend
- Flutter app handles both input and output over WebSocket:
  - **Input:** Capture microphone audio, stream raw audio frames to the Pipecat WebSocket
  - **Output:** Receive TTS audio frames from the WebSocket, play them back on the device speaker
- **UI animations:**
  - Outgoing audio indicator — animated waveform/pulse when the user is speaking (mic active)
  - Incoming audio indicator — animated waveform/pulse when the bot is responding (audio playing)
- **Firebase Realtime DB:** Display the live transcript (user + bot messages) on the Flutter screen, same as web
- **What we show:** Pipecat is transport-agnostic — full voice conversation over raw WebSocket, no Daily dependency, works in any mobile app

**🔑 No new keys needed.** Reuses `OPENAI_API_KEY`, `CARTESIA_API_KEY`, Firebase config. (No Daily key — that's the point.)

---

### Example 06: Recall.ai — Third-Party Meeting Input
**Goal:** Use Recall.ai to send a Pipecat bot into a Zoom/Google Meet/Teams call.

- Set up Recall.ai bot via their API
- Recall sends participant audio to a FastAPI WebSocket endpoint
- Pipecat processes the audio (STT -> LLM -> TTS) and sends replies back
- Bot joins a real meeting, listens, and responds
- **What we show:** Integrating Pipecat with third-party meeting platforms via Recall

**🔑 New keys to set up:**
| Key | Where to get it |
|-----|-----------------|
| `RECALL_API_KEY` | [Recall.ai Dashboard](https://app.recall.ai) → API Keys |

*Reuses from earlier:* `OPENAI_API_KEY`, `CARTESIA_API_KEY`, Firebase config

---

### Example 07: Human Avatar — Tavus
**Goal:** Add a realistic video avatar using Tavus CVI. Show two approaches: easy (Daily.co) and custom (WebRTC).

**Part A — Easy path with Daily.co:**
- Use `TavusVideoService` in the pipeline with Daily transport
- TTS audio is sent to Tavus, which returns synchronized avatar video
- The avatar appears in the Daily room as a video participant
- Minimal code change from previous examples

**Part B — Custom WebRTC approach:**
- Show how to set up a custom WebRTC connection to Tavus without Daily
- Web app handles the WebRTC peer connection directly
- **Web app frontend changes:** WebRTC video element, connection setup UI, ICE candidate handling

- **What we show:** Tavus works out of the box with Daily, but you can also go custom with WebRTC for full control

**🔑 New keys to set up:**
| Key | Where to get it |
|-----|-----------------|
| `TAVUS_API_KEY` | [Tavus Dashboard](https://platform.tavus.io) → API Keys |
| `TAVUS_REPLICA_ID` | Tavus Dashboard → Replicas → select or create a replica → copy ID |

*Reuses from earlier:* `DAILY_API_KEY`, `OPENAI_API_KEY`, `CARTESIA_API_KEY`, Firebase config

---

### Example 08: Human Avatar — HeyGen
**Goal:** Show that Pipecat supports other avatar providers too. Explained in the video (code walkthrough) but **not live-demoed** — no web-app/mobile-app UI. Backend sample code only.

- Use `HeyGenVideoService` / `HeyGenTransport`
- Compare with Tavus (latency, visual quality, language support)
- **What we show:** Pipecat's modular design — swapping avatar providers is a code-level change

**🔑 New keys to set up:**
| Key | Where to get it |
|-----|-----------------|
| `HEYGEN_API_KEY` | [HeyGen Dashboard](https://app.heygen.com) → Settings → API Keys |

*Reuses from earlier:* `DAILY_API_KEY`, `OPENAI_API_KEY`, `CARTESIA_API_KEY`

---

### Example 09: Advanced Use Cases
**Goal:** Standalone sample code showcasing production-grade patterns. Explained in the video (code walkthrough) but **not live-demoed** — no frontend/mobile UI, no running demo. Reference implementations for developers to explore on their own.

**🔑 No new keys needed.** All keys from previous examples are reused.

#### 9a: Multi-Model Customer Support Agent
- Use `LLMSwitcher` to route simple queries to a fast/cheap model (Haiku) and complex queries to a powerful model (Opus)
- Show automatic routing based on query classification

#### 9b: Travel Agent with Multi-Tool Chain
- Combine calendar, flight search, hotel search tools
- Show a multi-turn planning conversation

#### 9c: Recall + Custom Map Visualization
- Bot joins a meeting via Recall
- Extracts location mentions from the conversation
- Renders a live map on the frontend dashboard showing mentioned locations

#### 9d: Producer/Consumer Pattern
- Show how to scale: one producer pipeline feeds frames to multiple consumer pipelines
- Useful for broadcasting or multi-tenant setups

---

## Frontends

Both frontends share the same backend APIs and services (Firebase Realtime DB, Firebase config, etc.).

### Web App — React (`web-app/`)

- **Sidebar:** List of examples (01–09), click to activate
- **Main panel:**
  - Daily.co iframe (for examples using Daily transport)
  - Transcript panel (Firebase Realtime DB listener for observer demo)
  - Model dropdown (for model switching example)
  - Tool call log (for calendar/tool demos)
  - Controls: "Start Bot", "Stop Bot"
- **Tech:** React + TypeScript

### Mobile App — Flutter (`mobile-app/`)

- Same example list, same controls, same Firebase listeners
- Uses native microphone for WebSocket transport example (05)
- Uses Daily client SDK or WebSocket for audio I/O depending on the example
- **Tech:** Flutter + Dart

### Shared Services

Both frontends consume the same:
- **Firebase Realtime DB** — live transcript updates from observers
- **Firebase config** — single project, shared across web & mobile
- **Backend REST API** — start/stop bot, pass model selection, etc.

---

## Services & API Keys Required

| Service | Used In | Purpose |
|---------|---------|---------|
| Daily.co | 01, 02, 03, 04, 07, 08 | WebRTC transport |
| OpenAI | All | LLM (GPT-4o) + STT (Whisper) |
| Google Gemini | 04, 09 | Alternate LLM |
| Cartesia or ElevenLabs | All | TTS |
| Google Calendar API | 02 | Tool chain demo |
| Firebase Realtime DB | 03 | Real-time UI updates via observers |
| Recall.ai | 06, 09c | Meeting bot API |
| Tavus | 07 | Video avatar |
| HeyGen | 08 | Video avatar |

---

## Implementation Order

| Phase | Examples | Effort |
|-------|----------|--------|
| **Phase 1 — Core** | 01 Basic, 02 Tool Chain, 03 Observers | Foundation: Daily.co works → make it useful → see what's happening |
| **Phase 2 — Models** | 04 Model Switching | Show LLM flexibility |
| **Phase 3 — Inputs** | 05 WebSocket/Flutter, 06 Recall | Show transport flexibility |
| **Phase 4 — Avatars** | 07 Tavus, 08 HeyGen | Visual wow factor |
| **Phase 5 — Advanced** | 09a-d | Production patterns |

---

## Video Script Outline

1. **Intro** (1 min) — "Today I'll show you Pipecat, an open-source framework for voice AI"
2. **Architecture Diagram** (2 min) — Explain how Pipecat orchestrates multiple services (transport, STT, LLM, TTS, avatars) with a visual diagram
3. **Example 01** (3 min) — Build a voice bot from scratch with Daily.co, talk to it live
4. **Example 02** (3 min) — "Let's make it useful" — add Google Calendar tools, ask the bot about your schedule
5. **Example 03** (2 min) — "Let's see what's happening" — observers push live transcript to UI via Firebase Realtime DB
6. **Example 04** (2 min) — "What if I want a different model?" — select from a dropdown, bot uses that LLM
7. **Example 05** (3 min) — "What about mobile?" — Flutter app with bidirectional WebSocket audio, waveform animations, Firebase transcript
8. **Example 06** (3 min) — "What about existing meetings?" — Recall.ai bot joins a Zoom/Meet call
9. **Example 07** (3 min) — "What about a human face?" — Tavus avatar via Daily.co (easy path), then custom WebRTC (advanced)
10. **Example 08-09** (3 min) — Code walkthrough only — HeyGen as an alternative avatar provider, plus advanced patterns (multi-model routing, travel agent, producer/consumer)
11. **Outro** (1 min) — Recap + links

**Total estimated video:** ~27 minutes

---

## Implementation Workflow

We implement **one example at a time**: build it, verify it works, update the README, then move to the next. The repo has a single `README.md` that grows with each example.

### Step-by-step checklist

#### Example 01: Basic Daily.co Bot
- [x] Implement backend (`backend/examples/01_basic_daily/`)
- [x] Implement web-app support
- [ ] Implement mobile-app support
- [x] Verify: bot joins Daily room, voice conversation works
- [x] Update `README.md`: project intro, setup instructions, Example 01 usage
- [x] Write `backend/examples/01_basic_daily/WALKTHROUGH.md`: end-to-end explanation of how all pieces connect (pipeline, VAD, context, FastAPI ↔ bot subprocess, data flow diagram)

#### Example 02: Tool Chain — Google Calendar
- [x] Implement backend (`backend/examples/02_tool_chain/`)
- [x] Implement web-app support
- [ ] Implement mobile-app support
- [x] Verify: bot reads/creates calendar events via voice
- [ ] Update `README.md`: add Example 02 setup (Google Calendar credentials)
- [x] Write `backend/examples/02_tool_chain/WALKTHROUGH.md`: end-to-end explanation of function calling, tool registration, Google Calendar auth, and data flow diagram

#### Example 03: Observers — Firebase Realtime
- [x] Implement backend (`backend/examples/03_observers_ui/`)
- [x] Implement web-app Firebase listener + transcript panel
- [ ] Implement mobile-app Firebase listener + transcript panel
- [ ] Verify: live transcript appears on both web and mobile
- [ ] Update `README.md`: add Example 03 setup (Firebase config)
- [x] Write `backend/examples/03_observers_ui/WALKTHROUGH.md`: observer pattern, Firebase write, frontend listener, data flow diagram

#### Example 04: Model Switching
- [x] Implement backend (`backend/examples/04_model_switching/`)
- [x] Implement web-app model dropdown
- [ ] Implement mobile-app model dropdown
- [ ] Verify: selecting different models works, bot responds with chosen LLM
- [ ] Update `README.md`: add Example 04 setup (Gemini, Anthropic keys)
- [x] Write `backend/examples/04_model_switching/WALKTHROUGH.md`: LLM factory pattern, provider selection, data flow diagram

#### Example 05: WebSocket Transport — Flutter App
- [x] Implement backend (`backend/examples/05_websocket_flutter/`)
- [x] Implement mobile-app WebSocket audio (bidirectional) — `mobile-app/lib/services/pipecat_websocket.dart`
- [x] Implement mobile-app audio waveform animations — `mobile-app/lib/widgets/waveform_widget.dart`
- [x] Implement mobile-app Firebase transcript — `mobile-app/lib/services/firebase_transcript.dart`
- [x] Implement web-app support (ws_url display + Firebase transcript panel)
- [ ] Verify: full voice conversation over WebSocket from Flutter
- [ ] Update `README.md`: add Example 05 setup
- [x] Write `backend/examples/05_websocket_flutter/WALKTHROUGH.md`: transport swap, protobuf wire format, Flutter audio flow, data flow diagram

#### Example 06: Recall.ai — Meeting Bot
- [x] Implement backend (`backend/examples/06_recall_meeting/`)
- [x] Implement web-app controls (enter meeting URL, start bot, transcript panel)
- [ ] Implement mobile-app controls
- [x] Verify: bot joins a real Zoom/Meet call via Recall
- [ ] Update `README.md`: add Example 06 setup (Recall API key)
- [x] Write `backend/examples/06_recall_meeting/WALKTHROUGH.md`: Recall architecture, WebsocketClientTransport, polling flow, data flow diagram

#### Example 07: Human Avatar — Tavus
- [x] Implement backend — Part A: Daily.co + Tavus (`backend/examples/07_avatar_tavus/`)
- [ ] Implement backend — Part B: Custom WebRTC + Tavus
- [x] Implement web-app: Daily.co iframe (Part A)
- [ ] Implement web-app: custom WebRTC video UI (Part B)
- [ ] Implement mobile-app support
- [ ] Verify Part A: avatar appears and speaks in Daily room
- [ ] Verify Part B: avatar works via custom WebRTC connection
- [x] Write `backend/examples/07_avatar_tavus/WALKTHROUGH.md`: architecture diagram, TavusVideoService pipeline pattern, persona_id explanation
- [ ] Update `README.md`: add Example 07 setup (Tavus keys, both approaches)

#### Example 08: Human Avatar — HeyGen (code only)
- [ ] Implement backend sample (`backend/examples/08_avatar_heygen/`)
- [ ] Verify: sample runs standalone
- [ ] Update `README.md`: add Example 08 description and HeyGen key setup

#### Example 09: Advanced Use Cases (code only)
- [ ] Implement backend samples (`backend/examples/09_advanced/`)
- [ ] Verify: each sample runs standalone
- [ ] Update `README.md`: add Example 09 description and code walkthrough notes
