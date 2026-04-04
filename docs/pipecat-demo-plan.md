# Pipecat Feature Showcase — Demo Plan

## Overview

A progressive demo video project that starts simple and builds up complexity, showcasing Pipecat's key features. Each example builds on the previous one. A web dashboard (Python backend + frontend) lets the viewer switch between examples live.

---

## Project Structure

```
pipecate-demo-examples/
├── backend/                    # FastAPI server (shared across all examples)
│   ├── app.py                  # Lean entry point — lifespan, shared state, router registration
│   ├── requirements.txt
│   ├── observers/
│   │   └── firebase_observer.py    # Shared FirebaseTranscriptObserver + init helpers
│   ├── api/
│   │   ├── daily.py                # Daily.co HTTP client helpers
│   │   ├── tavus.py                # Tavus HTTP client helpers
│   │   └── recall.py               # Recall.ai HTTP client helpers
│   └── examples/
│       ├── 01_basic_daily/
│       │   ├── bot.py
│       │   └── router.py           # /api/daily-bot/*
│       ├── 02_tool_chain/
│       │   ├── bot.py
│       │   └── router.py           # /api/calendar-bot/*
│       ├── 03_observers_ui/
│       │   ├── bot.py
│       │   └── router.py           # /api/transcript-bot/*
│       ├── 04_websocket_flutter/
│       │   ├── bot.py
│       │   └── router.py           # /api/websocket-bot/*
│       ├── 05_twilio_phone/
│       │   ├── bot.py
│       │   └── router.py           # /api/phone-bot/*
│       ├── 06_recall_meeting/
│       │   ├── bot.py
│       │   └── router.py           # /api/meeting-bot/*
│       ├── 07_avatar_tavus/
│       │   ├── bot.py
│       │   └── router.py           # /api/avatar-iframe/*
│       ├── 08_avatar_tavus_webrtc/
│       │   ├── bot.py
│       │   └── router.py           # /api/avatar-webrtc/*
│       ├── 09_avatar_heygen/
│       └── 10_advanced/
├── shared/                     # Shared config across web & mobile
│   └── firebase_config.json    # Firebase project config (Realtime DB, etc.)
├── web-app/               # React web app (route-based navigation via React Router)
│   ├── package.json
│   ├── src/
│   │   ├── App.tsx             # BrowserRouter + NavLink sidebar + Route-based rendering
│   │   ├── components/
│   │   ├── api/
│   │   │   └── backendClient.ts    # Feature-named API endpoints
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
│   │   │   └── websocket_screen.dart   # Example 04 UI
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
- **Carries forward:** Google Calendar tool chain from Example 02
- **What we show:** "Now let's see what's happening under the hood" — observers tap into frames, Firebase Realtime pushes updates instantly to any connected client

**🔑 New keys to set up:**
| Key | Where to get it |
|-----|-----------------|
| `FIREBASE_SERVICE_ACCOUNT` | [Firebase Console](https://console.firebase.google.com) → Project Settings → Service Accounts → Generate new private key |
| `FIREBASE_DATABASE_URL` | Firebase Console → Realtime Database → Create Database → copy the URL |
| `VITE_FIREBASE_DATABASE_URL` | Same URL as above — `VITE_` prefix exposes it to the React frontend |

*Reuses from earlier:* `DAILY_API_KEY`, `OPENAI_API_KEY`, `CARTESIA_API_KEY`

---

### Example 04: WebSocket Transport — Flutter App
**Goal:** Replace Daily with raw WebSocket transport; full bidirectional audio via WebSocket from a Flutter app.

- Use `WebSocketServerTransport` on the backend
- Flutter app handles both input and output over WebSocket:
  - **Input:** Capture microphone audio, stream raw audio frames to the Pipecat WebSocket
  - **Output:** Receive TTS audio frames from the WebSocket, play them back on the device speaker
- **UI animations:**
  - Outgoing audio indicator — animated waveform/pulse when the user is speaking (mic active)
  - Incoming audio indicator — animated waveform/pulse when the bot is responding (audio playing)
- **Firebase Realtime DB:** Display the live transcript (user + bot messages) on the Flutter screen, same as web
- **Carries forward:** Google Calendar tool chain from Example 02
- **What we show:** Pipecat is transport-agnostic — full voice conversation over raw WebSocket, no Daily dependency, works in any mobile app

**🔑 No new keys needed.** Reuses `OPENAI_API_KEY`, `CARTESIA_API_KEY`, Firebase config. (No Daily key — that's the point.)

---

### Example 05: Twilio Phone Call
**Goal:** Show that Pipecat works over PSTN — a regular phone call, no app required. The bot picks up a Twilio phone number and has a full voice conversation with the caller.

- Use Twilio's Media Streams (WebSocket) to receive/send audio from a live phone call
- Pipecat receives raw mulaw audio from Twilio, decodes it, runs the full STT → LLM → TTS pipeline, and streams TTS audio back to Twilio
- Caller dials the Twilio number → bot answers → full voice conversation
- Transcript appears on the web dashboard via the Firebase observer (same as Example 03)
- **Carries forward:** Google Calendar tool chain from Example 02, Firebase observer from Example 03
- **What we show:** Pipecat is transport-agnostic — swapping a Daily.co room for a phone call is just a transport change, not a pipeline rewrite

**Architecture:**
```
Caller → Twilio PSTN → Twilio Media Streams (WebSocket) → FastAPI WS endpoint → Pipecat pipeline
                                                                                    └→ STT → LLM → TTS → back to Twilio → Caller
                                                                                    └→ FirebaseObserver → web dashboard transcript
```

**Key code:**
```python
transport = TwilioTransport(websocket, params=TwilioParams(sample_rate=8000, ...))
Pipeline([transport.input(), stt, llm, tts, transport.output()])
```

**🔑 New keys to set up:**
| Key | Where to get it |
|-----|-----------------|
| `TWILIO_ACCOUNT_SID` | [Twilio Console](https://console.twilio.com) → Account Info |
| `TWILIO_AUTH_TOKEN` | Twilio Console → Account Info |
| `TWILIO_PHONE_NUMBER` | Twilio Console → Phone Numbers → Buy a number |

*Reuses from earlier:* `OPENAI_API_KEY`, `CARTESIA_API_KEY`, Firebase config

---

### Example 06: Recall.ai — Third-Party Meeting Input
**Goal:** Use Recall.ai to send a Pipecat bot into a Zoom/Google Meet/Teams call.

- Set up Recall.ai bot via their API
- Recall sends participant audio to a FastAPI WebSocket endpoint
- Pipecat processes the audio (STT -> LLM -> TTS) and sends replies back
- Bot joins a real meeting, listens, and responds
- **Carries forward:** Google Calendar tool chain from Example 02
- **What we show:** Integrating Pipecat with third-party meeting platforms via Recall

**🔑 New keys to set up:**
| Key | Where to get it |
|-----|-----------------|
| `RECALL_API_KEY` | [Recall.ai Dashboard](https://app.recall.ai) → API Keys |

*Reuses from earlier:* `OPENAI_API_KEY`, `CARTESIA_API_KEY`, Firebase config

---

### Example 07: Human Avatar — Tavus (iframe)
**Goal:** Add a realistic video avatar using Tavus CVI — easy path. Embed the Tavus conversation in an iframe; Tavus handles all WebRTC and UI internally.

- Use `TavusTransport` in the Pipecat pipeline — no Daily room needed
- Backend calls Tavus API to create a conversation, spawns bot, returns `conversation_url`
- Frontend embeds `conversation_url` in an `<iframe>` — avatar appears, user speaks directly
- **Carries forward:** Google Calendar tool chain from Example 02
- **What we show:** One transport swap (`DailyTransport` → `TavusTransport`) adds a full video avatar with minimal frontend code

**🔑 New keys to set up:**
| Key | Where to get it |
|-----|-----------------|
| `TAVUS_API_KEY` | [Tavus Dashboard](https://platform.tavus.io) → API Keys |
| `TAVUS_REPLICA_ID` | Tavus Dashboard → Replicas → select or create a replica → copy ID |

*Reuses from earlier:* `OPENAI_API_KEY`, `CARTESIA_API_KEY`

---

### Example 08: Human Avatar — Tavus (Custom WebRTC)
**Goal:** Same Tavus avatar as Example 07, but join the underlying Daily.co room programmatically using `@daily-co/daily-js` instead of an iframe.

- Same `bot.py` pipeline as Example 07 — only the frontend integration changes
- Use `Daily.createCallObject()` (headless, no iframe) to join the `tavus.daily.co/…` room
- Subscribe to the `"track-started"` event → render the avatar's video track in a `<video>` element
- Connection info strip logs each WebRTC step: SDP offer/answer, ICE, track subscription
- **Carries forward:** Google Calendar tool chain from Example 02
- **What we show:** Tavus rooms are Daily.co rooms; `daily-js` exposes the WebRTC lifecycle as JavaScript events, giving full UI control — no Tavus chrome, no iframe sandbox

**🔑 No new keys needed.** Reuses `TAVUS_API_KEY`, `TAVUS_REPLICA_ID`, `OPENAI_API_KEY`, `CARTESIA_API_KEY`

---

### Example 09: Human Avatar — HeyGen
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

### Example 10: Advanced Use Cases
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

- **Sidebar:** Permanent `<NavLink>` list using React Router; active item highlighted automatically
- **Routing:** URL-based — each example has its own path (e.g. `/daily-bot`, `/calendar-bot`, `/transcript-bot`, etc.); supports deep-linking and browser back/forward
- **Main panel:**
  - Daily.co iframe (for examples using Daily transport)
  - Transcript panel (Firebase Realtime DB listener for observer demo)
  - Tool call log (for calendar/tool demos)
  - Controls: "Start Bot", "Stop Bot"
- **Tech:** React + TypeScript + React Router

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
| Daily.co | 01, 02, 03 | WebRTC transport |
| OpenAI | All | LLM (GPT-4o) + STT (Whisper) |
| Google Gemini | 10 | Alternate LLM |
| Cartesia or ElevenLabs | All | TTS |
| Google Calendar API | 02 | Tool chain demo |
| Firebase Realtime DB | 03, 04 | Real-time UI updates via observers |
| Twilio | 05 | PSTN phone call transport |
| Recall.ai | 06, 10c | Meeting bot API |
| Tavus | 07, 08 | Video avatar (iframe + custom WebRTC) |
| HeyGen | 09 | Video avatar |

---

## Implementation Order

| Phase | Examples | Effort |
|-------|----------|--------|
| **Phase 1 — Core** | 01 Basic, 02 Tool Chain, 03 Observers | Foundation: Daily.co works → make it useful → see what's happening |
| **Phase 2 — Mobile** | 04 WebSocket/Flutter | Show transport flexibility — no Daily dependency |
| **Phase 3 — Phone** | 05 Twilio Phone Call | Show PSTN transport, no app required |
| **Phase 4 — Avatars** | 07 Tavus iframe, 08 Tavus WebRTC, 09 HeyGen | Visual wow factor + WebRTC deep-dive |
| **Phase 5 — Advanced** | 10a-d | Production patterns |

---

## Video Script Outline

1. **Intro** (1 min) — "Today I'll show you Pipecat, an open-source framework for voice AI"
2. **Architecture Diagram** (2 min) — Explain how Pipecat orchestrates multiple services (transport, STT, LLM, TTS, avatars) with a visual diagram
3. **Example 01** (3 min) — Build a voice bot from scratch with Daily.co, talk to it live
4. **Example 02** (3 min) — "Let's make it useful" — add Google Calendar tools, ask the bot about your schedule
5. **Example 03** (2 min) — "Let's see what's happening" — observers push live transcript to UI via Firebase Realtime DB
6. **Example 04** (3 min) — "What about mobile?" — Flutter app with bidirectional WebSocket audio, waveform animations, Firebase transcript
7. **Example 05** (2 min) — "What about a phone call?" — dial a Twilio number, bot answers, full voice conversation over PSTN
8. **Example 06** (3 min) — "What about existing meetings?" — Recall.ai bot joins a Zoom/Meet call
9. **Example 07** (2 min) — "What about a human face?" — Tavus avatar, iframe embed, one transport swap
10. **Example 08** (2 min) — "What if I want full control?" — same avatar, join via daily-js, custom `<video>` element
11. **Example 09-10** (3 min) — Code walkthrough only — HeyGen as an alternative avatar provider, plus advanced patterns (multi-model routing, travel agent, producer/consumer)
12. **Outro** (1 min) — Recap + links

**Total estimated video:** ~28 minutes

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

#### Example 04: WebSocket Transport — Flutter App
- [x] Implement backend (`backend/examples/04_websocket_flutter/`)
- [x] Implement mobile-app WebSocket audio (bidirectional) — `mobile-app/lib/services/pipecat_websocket.dart`
- [x] Implement mobile-app audio waveform animations — `mobile-app/lib/widgets/waveform_widget.dart`
- [x] Implement mobile-app Firebase transcript — `mobile-app/lib/services/firebase_transcript.dart`
- [x] Implement web-app support (ws_url display + Firebase transcript panel)
- [ ] Verify: full voice conversation over WebSocket from Flutter
- [ ] Update `README.md`: add Example 04 setup
- [x] Write `backend/examples/04_websocket_flutter/WALKTHROUGH.md`: transport swap, protobuf wire format, Flutter audio flow, data flow diagram

#### Example 05: Twilio Phone Call
- [x] Implement backend (`backend/examples/05_twilio_phone/`) — `FastAPIWebsocketTransport` + `TwilioFrameSerializer`, mulaw audio handling, Twilio Media Streams WebSocket endpoint
- [x] Implement web-app support — show call status and live transcript via Firebase
- [x] Carry forward Google Calendar tool chain (same as Examples 02–03)
- [x] Carry forward Firebase observer (same as Example 03)
- [ ] Verify: dial the Twilio number, bot answers and has a full voice conversation
- [ ] Update `README.md`: add Example 05 setup (Twilio keys, webhook config)
- [x] Write `backend/examples/05_twilio_phone/WALKTHROUGH.md`: Twilio Media Streams architecture, mulaw encoding, FastAPI WS endpoint, data flow diagram

#### Example 06: Recall.ai — Meeting Bot
- [x] Implement backend (`backend/examples/06_recall_meeting/`)
- [x] Implement web-app controls (enter meeting URL, start bot, transcript panel)
- [ ] Implement mobile-app controls
- [x] Verify: bot joins a real Zoom/Meet call via Recall
- [ ] Update `README.md`: add Example 06 setup (Recall API key)
- [x] Write `backend/examples/06_recall_meeting/WALKTHROUGH.md`: Recall architecture, WebsocketClientTransport, polling flow, data flow diagram

#### Example 07: Human Avatar — Tavus (iframe)
- [x] Implement backend (`backend/examples/07_avatar_tavus/bot.py`, `/api/avatar-iframe/start`, `/api/avatar-iframe/stop`)
- [x] Implement web-app: iframe embed — `web-app/src/components/TavusAvatar.tsx`
- [ ] Implement mobile-app support
- [ ] Verify: avatar appears and speaks in iframe
- [x] Write `backend/examples/07_avatar_tavus/WALKTHROUGH.md`
- [ ] Update `README.md`: add Example 07 setup (Tavus keys)

#### Example 08: Human Avatar — Tavus (Custom WebRTC)
- [x] Implement backend (`backend/examples/08_avatar_tavus_webrtc/bot.py`, `/api/avatar-webrtc/start`, `/api/avatar-webrtc/stop`)
- [x] Implement web-app: daily-js headless join, custom `<video>` — `web-app/src/components/TavusAvatarWebRTC.tsx`
- [ ] Implement mobile-app support
- [ ] Verify: avatar video track renders in custom `<video>` element
- [ ] Write `backend/examples/08_avatar_tavus_webrtc/WALKTHROUGH.md`
- [ ] Update `README.md`: add Example 08 description

#### Example 09: Human Avatar — HeyGen (code only)
- [ ] Implement backend sample (`backend/examples/09_avatar_heygen/`)
- [ ] Verify: sample runs standalone
- [ ] Update `README.md`: add Example 09 description and HeyGen key setup

#### Example 10: Advanced Use Cases (code only)
- [ ] Implement backend samples (`backend/examples/10_advanced/`)
- [ ] Verify: each sample runs standalone
- [ ] Update `README.md`: add Example 10 description and code walkthrough notes
