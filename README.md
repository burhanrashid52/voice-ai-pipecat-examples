# Example 01 — Basic Daily.co Bot

A minimal Pipecat voice bot using Daily.co for transport, OpenAI Whisper for STT, GPT-4o for LLM, and Cartesia for TTS.

## Project Structure

```
pipecate-demo-examples/
├── backend/
│   ├── main.py             # FastAPI app + route + bot pipeline
│   ├── requirements.txt
│   └── api/
│       └── daily.py        # Daily.co API helper
├── web-app/
│   └── src/
│       ├── App.tsx
│       ├── api/backendClient.ts
│       └── components/DailyRoom.tsx
└── .env.example
```

## Setup

### 1. Configure environment

```bash
cp .env.example .env
# Fill in your API keys in .env
```

**Required keys:**

| Key | Where to get it |
|-----|-----------------|
| `DAILY_API_KEY` | [Daily Dashboard](https://dashboard.daily.co) → Developers → API Keys |
| `OPENAI_API_KEY` | [OpenAI Platform](https://platform.openai.com/api-keys) |
| `CARTESIA_API_KEY` | [Cartesia Dashboard](https://play.cartesia.ai) → API Keys |
| `CARTESIA_VOICE_ID` | Cartesia Dashboard → Voices → pick a voice → copy ID |

### 2. Backend

```bash
cd backend
python3.12 -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --port 7860 --reload
```

### 3. Web app

```bash
cd web-app
npm install
npm run dev
```

Open http://localhost:5173

## How it works

1. Click **Start Bot** — backend creates a Daily room and spawns the bot pipeline
2. Daily iframe loads — click "Join" and allow microphone access
3. Talk to the bot: Whisper STT → GPT-4o → Cartesia TTS
4. Click **Stop Bot** to end the session

## Pipeline

```python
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
