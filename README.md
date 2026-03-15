# Pipecat Feature Showcase

A progressive demo project showing Pipecat's key features, built as a series of examples for a video tutorial. Each example builds on the previous one.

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

*More examples coming soon: tool calling, observers/Firebase, model switching, WebSocket/Flutter, Recall.ai, Tavus/HeyGen avatars.*
