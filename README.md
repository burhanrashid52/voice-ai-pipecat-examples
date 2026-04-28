# Pipecat Feature Showcase

A progressive demo project showing Pipecat's key features, built as a series of examples for a video tutorial. Each example builds on the previous one.

## Video Walkthrough

[![How to Build an AI Voice Agent Using Pipecat](https://img.youtube.com/vi/9lKkAXTh2vs/maxresdefault.jpg)](https://www.youtube.com/watch?v=9lKkAXTh2vs)

**[How to Build an AI Voice Agent Using Pipecat (feat. Daily.co, Twilio, Recall, Tavus, Flutter)](https://www.youtube.com/watch?v=9lKkAXTh2vs)**

### Chapters
| Timestamp | Topic |
|-----------|-------|
| [0:00](https://www.youtube.com/watch?v=9lKkAXTh2vs&t=0s) | Intro and Demo |
| [1:31](https://www.youtube.com/watch?v=9lKkAXTh2vs&t=91s) | Why Use Pipecat? |
| [3:14](https://www.youtube.com/watch?v=9lKkAXTh2vs&t=194s) | Example 1: Daily.co Agent |
| [8:46](https://www.youtube.com/watch?v=9lKkAXTh2vs&t=526s) | Example 2: Add Tools (Google Calendar) |
| [13:25](https://www.youtube.com/watch?v=9lKkAXTh2vs&t=805s) | Example 3: Real-time Updates — Observers and Firebase |
| [18:28](https://www.youtube.com/watch?v=9lKkAXTh2vs&t=1108s) | Example 4: Custom WebSockets for Mobile Apps (Flutter) |
| [24:22](https://www.youtube.com/watch?v=9lKkAXTh2vs&t=1462s) | Example 5: Real Phone Calls — Twilio |
| [31:32](https://www.youtube.com/watch?v=9lKkAXTh2vs&t=1892s) | Example 6: Join Meeting — Recall Custom Frame Serializers |
| [37:58](https://www.youtube.com/watch?v=9lKkAXTh2vs&t=2278s) | Example 7: Adding Human Avatars — Tavus |
| [40:49](https://www.youtube.com/watch?v=9lKkAXTh2vs&t=2449s) | Custom WebRTC Handling Human Avatar |
| [43:19](https://www.youtube.com/watch?v=9lKkAXTh2vs&t=2599s) | Repo Structure and Wrap-up |

---

## Project Structure

```
pipecate-demo-examples/
├── backend/                    # FastAPI server (shared across all examples)
│   ├── app.py
│   ├── requirements.txt
│   └── examples/
│       └── 01_basic_daily/
│           └── bot.py
├── web-app/                    # React + TypeScript frontend
│   └── src/
│       ├── api/backendClient.ts
│       └── components/DailyRoom.tsx
├── .env.example
└── README.md
```

---

## Setup

### 1. Clone and configure environment

```bash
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

Open http://localhost:5173

---

## Example 01: Basic Daily.co Bot

> **Video:** [3:14 — Example 1: Daily.co Agent](https://www.youtube.com/watch?v=9lKkAXTh2vs&t=194s)

**What it shows:** Pipecat basics — pipeline, transport, STT/LLM/TTS in ~30 lines.

```
Pipeline([transport.input(), stt, user_agg, llm, tts, transport.output(), asst_agg])
```

**Flow:**
1. Click **Start Bot** in the web app
2. Backend creates a Daily room and spawns `bot.py`
3. Daily iframe loads — click "Join" and allow microphone
4. Talk to the bot; it listens (Whisper STT), thinks (GPT-4o), and replies (Cartesia TTS)
5. Click **Stop Bot** to end the session

**Required API keys:**

| Key | Where to get it |
|-----|-----------------|
| `DAILY_API_KEY` | [Daily Dashboard](https://dashboard.daily.co) → Developers → API Keys |
| `OPENAI_API_KEY` | [OpenAI Platform](https://platform.openai.com/api-keys) |
| `CARTESIA_API_KEY` | [Cartesia Dashboard](https://play.cartesia.ai) → API Keys |
| `CARTESIA_VOICE_ID` | Cartesia Dashboard → Voices → pick a voice → copy ID |

---

## Example 02: Tool Chain — Google Calendar

> **Video:** [8:46 — Example 2: Add Tools (Google Calendar)](https://www.youtube.com/watch?v=9lKkAXTh2vs&t=526s)

**What it shows:** Function calling — give the bot access to Google Calendar so it can fetch events and create new ones, all over voice.

**What's new vs Example 01:** Tool functions registered on the LLM and a `tools` list in the context. The pipeline is unchanged.

**Required API keys** (in addition to Example 01):

| Key | Where to get it |
|-----|-----------------|
| `GOOGLE_CALENDAR_CREDENTIALS` | Google Cloud Console → Service Accounts → create key → paste JSON as one-line string |
| `GOOGLE_CALENDAR_ID` | Google Calendar → Settings → Calendar ID (or `primary`) |

---

## Example 03: Real-time Updates — Observers + Firebase

> **Video:** [13:25 — Example 3: Real-time Updates — Observers and Firebase](https://www.youtube.com/watch?v=9lKkAXTh2vs&t=805s)

**What it shows:** Pipecat observers — tap every frame in the pipeline without modifying it. A custom `FirebaseTranscriptObserver` pushes live transcripts to Firebase Realtime Database; the React frontend renders them word-by-word as the LLM streams.

**What's new vs Example 02:** One observer attached to `PipelineTask`. The pipeline is unchanged.

**Required API keys** (in addition to Example 02):

| Key | Where to get it |
|-----|-----------------|
| `FIREBASE_SERVICE_ACCOUNT` | Firebase Console → Project Settings → Service Accounts → Generate private key |
| `FIREBASE_DATABASE_URL` | Firebase Console → Realtime Database → copy URL |
| `VITE_FIREBASE_DATABASE_URL` | Same URL, `VITE_` prefix so Vite exposes it to the browser |

---

## Example 04: Custom WebSockets — Flutter Mobile App

> **Video:** [18:28 — Example 4: Custom WebSockets for Mobile Apps (Flutter)](https://www.youtube.com/watch?v=9lKkAXTh2vs&t=1108s)

**What it shows:** Replacing Daily.co WebRTC with a raw `WebsocketServerTransport`. The Flutter mobile app streams raw PCM audio over the WebSocket using Pipecat's protobuf frame format — no browser, no Daily dependency.

**What's new vs Example 03:** One-line transport swap (`DailyTransport` → `WebsocketServerTransport`). STT, LLM, TTS, and Firebase observer are unchanged.

**No new API keys required.**

---

## Example 05: Real Phone Calls — Twilio

> **Video:** [24:22 — Example 5: Real Phone Calls — Twilio](https://www.youtube.com/watch?v=9lKkAXTh2vs&t=1462s)

**What it shows:** Pipecat over PSTN — a regular phone call, no app needed. Twilio Media Streams delivers mulaw audio over WebSocket; `TwilioFrameSerializer` handles the codec conversion so the pipeline sees normal `AudioRawFrame` objects.

**What's new vs Example 04:** `FastAPIWebsocketTransport` + `TwilioFrameSerializer`. The pipeline is identical.

**Required API keys** (in addition to Example 03):

| Key | Where to get it |
|-----|-----------------|
| `TWILIO_ACCOUNT_SID` | [Twilio Console](https://console.twilio.com) → Account Info |
| `TWILIO_AUTH_TOKEN` | Twilio Console → Account Info |
| `TWILIO_PHONE_NUMBER` | Twilio Console → Phone Numbers → Buy a number |
| `PUBLIC_WS_BASE_URL` | Your public server URL, e.g. from ngrok (`ngrok http 7860`) |

---

## Example 06: Join Any Meeting — Recall.ai

> **Video:** [31:32 — Example 6: Join Meeting — Recall Custom Frame Serializers](https://www.youtube.com/watch?v=9lKkAXTh2vs&t=1892s)

**What it shows:** A Pipecat bot that joins Zoom, Google Meet, or Teams via Recall.ai. A custom `RecallFrameSerializer` decodes Recall's JSON audio events into `InputAudioRawFrame` objects — the rest of the pipeline (STT → LLM → TTS → Firebase) is unchanged.

**What's new vs Example 05:** Custom serializer + Recall API integration. No subprocess — bot runs as an asyncio task inside the FastAPI WebSocket handler.

**Required API keys** (in addition to Example 03):

| Key | Where to get it |
|-----|-----------------|
| `RECALLAI_API_KEY` | [app.recall.ai](https://app.recall.ai) → API Keys |
| `RECALLAI_REGION` | e.g. `us-west-2` (default) |
| `PUBLIC_WS_BASE_URL` | Your public server URL (ngrok for local dev) |

---

## Example 07: Human Avatar — Tavus (iframe)

> **Video:** [37:58 — Example 7: Adding Human Avatars — Tavus](https://www.youtube.com/watch?v=9lKkAXTh2vs&t=2278s)

**What it shows:** Swapping `DailyTransport` for `TavusTransport` to get a synchronized video avatar. The user sees a realistic talking face that lip-syncs to Cartesia TTS in real time. The Tavus `conversation_url` is embedded in an `<iframe>` — minimal frontend code.

**What's new vs Example 01:** `TavusTransport` instead of `DailyTransport`. Pipeline structure is identical.

**Required API keys** (in addition to Example 01):

| Key | Where to get it |
|-----|-----------------|
| `TAVUS_API_KEY` | [platform.tavus.io](https://platform.tavus.io) → API Keys |
| `TAVUS_REPLICA_ID` | Tavus Dashboard → Replicas → copy ID |
| `TAVUS_PERSONA_ID` | Optional — defaults to `pipecat-stream` (lip-sync mode) |

---

## Example 08: Human Avatar — Tavus (Custom WebRTC)

> **Video:** [40:49 — Custom WebRTC Handling Human Avatar](https://www.youtube.com/watch?v=9lKkAXTh2vs&t=2449s)

**What it shows:** Same Tavus avatar as Example 07, but the frontend uses `@daily-co/daily-js` to join the underlying Daily.co room programmatically and renders the avatar's video track in a plain `<video>` element — no Tavus iframe, full UI control.

**What's new vs Example 07:** Frontend only — the Pipecat pipeline is identical. `DailyIframe.createCallObject()` handles SDP negotiation and ICE; a `track-started` event wires the avatar video track to a `<video>` element.

**Required API keys:** Same as Example 07.
