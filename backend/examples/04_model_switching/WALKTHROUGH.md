# Example 04 — Model Switching: Walkthrough

This example shows that Pipecat is **model-agnostic**. You pick an LLM from a dropdown in the web app, click Start, and Pipecat uses that model for the session — no pipeline changes, no restart logic.

---

## What's new vs Example 01

| Layer | Example 01 | Example 04 |
|-------|-----------|-----------|
| Backend endpoint | hardcoded `gpt-4o` | accepts `?model=` query param |
| Bot subprocess | hardcoded `OpenAILLMService` | `_build_llm(model)` factory picks the right service |
| Frontend | Start button only | Model dropdown + Start button |
| Supported providers | OpenAI | OpenAI, Google Gemini, Anthropic Claude |

Everything else — transport, STT, TTS, pipeline structure, VAD — stays identical.

---

## How it works

### 1. Frontend: model dropdown

`web-app/src/components/ModelSwitching.tsx` renders a `<select>` populated from `MODEL_OPTIONS` (defined in `backendClient.ts`). When the user clicks **Start Bot**, the selected model value is sent to the backend:

```
POST /api/04/start?model=gemini-2.0-flash
```

### 2. Backend endpoint

`backend/app.py` — `/api/04/start`:

```python
@app.post("/api/04/start")
async def start_bot_04(model: str = "gpt-4o"):
    if model not in SUPPORTED_MODELS:
        return JSONResponse({"error": "..."}, status_code=400)
    # ... create room, mint tokens ...
    proc = subprocess.Popen(
        [sys.executable, bot_script, "-u", room.url, "-t", bot_token, "-m", model]
    )
```

The `model` string is forwarded as the `-m` flag to the bot subprocess.

### 3. Bot: LLM factory

`backend/examples/04_model_switching/bot.py` — `_build_llm(model)`:

```python
SUPPORTED_MODELS = {
    "gpt-4o": "openai",
    "gpt-4o-mini": "openai",
    "gemini-2.0-flash": "google",
    "gemini-1.5-pro": "google",
    "claude-sonnet-4-6": "anthropic",
    "claude-haiku-4-5-20251001": "anthropic",
}

def _build_llm(model: str):
    provider = SUPPORTED_MODELS[model]
    if provider == "openai":
        return OpenAILLMService(api_key=..., model=model)
    if provider == "google":
        return GoogleLLMService(api_key=..., model=model)
    if provider == "anthropic":
        return AnthropicLLMService(api_key=..., model=model)
```

The returned service is dropped straight into the pipeline — no other changes needed.

### 4. Pipeline (unchanged)

```python
Pipeline([
    transport.input(),   # Daily WebRTC audio in
    stt,                 # OpenAI Whisper — speech to text
    context_aggregator.user(),
    llm,                 # ← whatever _build_llm() returned
    tts,                 # Cartesia — text to speech
    transport.output(),  # Daily WebRTC audio out
    context_aggregator.assistant(),
])
```

Pipecat's `LLMService` interface is consistent across providers — the pipeline doesn't care which one is plugged in.

---

## Data flow

```
Browser (Daily iframe)
    │  audio in
    ▼
DailyTransport.input()
    │  AudioRawFrame
    ▼
OpenAISTTService  (Whisper)
    │  TranscriptionFrame
    ▼
ContextAggregator.user()
    │  OpenAILLMContextFrame
    ▼
[OpenAI / Google / Anthropic] LLMService   ← selected by -m flag
    │  LLMTextFrame (streamed)
    ▼
CartesiaTTSService
    │  AudioRawFrame
    ▼
DailyTransport.output()
    │  audio out
    ▼
Browser (Daily iframe)
```

---

## API keys needed

| Key | Provider | Where to get it |
|-----|----------|-----------------|
| `OPENAI_API_KEY` | OpenAI | platform.openai.com → API Keys |
| `GOOGLE_API_KEY` | Google Gemini | aistudio.google.com → Create API Key |
| `ANTHROPIC_API_KEY` | Anthropic Claude | console.anthropic.com → API Keys |
| `DAILY_API_KEY` | Daily.co | dashboard.daily.co → Developers → API Keys |
| `CARTESIA_API_KEY` | Cartesia | play.cartesia.ai → API Keys |

You only need the keys for the providers you want to use. If `GOOGLE_API_KEY` is missing and the user picks Gemini, the bot subprocess will crash on startup — the error will appear in the server terminal.

---

## Supported models

| Model ID | Provider | Notes |
|----------|----------|-------|
| `gpt-4o` | OpenAI | Default |
| `gpt-4o-mini` | OpenAI | Faster, cheaper |
| `gemini-2.0-flash` | Google | Fast multimodal |
| `gemini-1.5-pro` | Google | Higher quality |
| `claude-sonnet-4-6` | Anthropic | Balanced |
| `claude-haiku-4-5-20251001` | Anthropic | Fastest, cheapest |

To add a new model, add it to `SUPPORTED_MODELS` in both `app.py` and `bot.py`, and add an entry to `MODEL_OPTIONS` in `backendClient.ts`.
