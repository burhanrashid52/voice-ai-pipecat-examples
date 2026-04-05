import asyncio
import os
import sys
from datetime import datetime, timezone

import aiohttp
from contextlib import asynccontextmanager
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from loguru import logger

from pipecat.audio.vad.silero import SileroVADAnalyzer
from pipecat.audio.vad.vad_analyzer import VADParams
from pipecat.frames.frames import LLMMessagesFrame
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.runner import PipelineRunner
from pipecat.pipeline.task import PipelineParams, PipelineTask
from pipecat.processors.aggregators.openai_llm_context import OpenAILLMContext
from pipecat.services.cartesia.tts import CartesiaTTSService
from pipecat.services.openai.llm import OpenAILLMService
from pipecat.services.openai.stt import OpenAISTTService
from pipecat.transports.daily.transport import DailyParams, DailyTransport
from pipecat.transports.daily.utils import DailyRESTHelper

from backend.api.daily import create_room_with_tokens, delete_room
from backend.api.google_calendar import get_upcoming_events, create_event, CALENDAR_TOOLS

load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), "../.env"))

logger.remove(0)
logger.add(sys.stderr, level="DEBUG")


# ---------------------------------------------------------------------------
# Bot
# ---------------------------------------------------------------------------

async def run_bot(room_url: str, token: str):
    transport = DailyTransport(
        room_url,
        token,
        "CalendarBot",
        DailyParams(
            audio_in_enabled=True,
            audio_out_enabled=True,
            vad_enabled=True,
            vad_analyzer=SileroVADAnalyzer(params=VADParams(stop_secs=0.8)),
        ),
    )

    stt = OpenAISTTService(api_key=os.environ["OPENAI_API_KEY"])
    llm = OpenAILLMService(api_key=os.environ["OPENAI_API_KEY"], model="gpt-4o")
    tts = CartesiaTTSService(
        api_key=os.environ["CARTESIA_API_KEY"],
        voice_id=os.environ.get("CARTESIA_VOICE_ID", "79a125e8-cd45-4c13-8a67-188112f4dd22"),
    )

    llm.register_function("get_upcoming_events", get_upcoming_events)
    llm.register_function("create_event", create_event)

    messages = [
        {
            "role": "system",
            "content": (
                "You are a helpful voice assistant with access to the user's Google Calendar. "
                "You can fetch upcoming events and create new events using the tools provided. "
                "Keep replies concise — one or two sentences. "
                "When reporting events, read them naturally (e.g. 'You have a team standup at 10am'). "
                "When asked to create an event, confirm what you created. "
                "You are in a live voice conversation, so avoid lists or markdown. "
                f"Today's date and time (UTC): {datetime.now(timezone.utc).strftime('%A, %B %d, %Y at %H:%M UTC')}."
            ),
        }
    ]

    context = OpenAILLMContext(messages, CALENDAR_TOOLS)
    context_aggregator = llm.create_context_aggregator(context)

    pipeline = Pipeline(
        [
            transport.input(),
            stt,
            context_aggregator.user(),
            llm,
            tts,
            transport.output(),
            context_aggregator.assistant(),
        ]
    )

    task = PipelineTask(pipeline, params=PipelineParams(allow_interruptions=True))

    @transport.event_handler("on_first_participant_joined")
    async def on_first_participant_joined(transport, participant):
        await transport.capture_participant_transcription(participant["id"])
        messages.append({
            "role": "user",
            "content": "Please greet the user and let them know you can help with their calendar.",
        })
        await task.queue_frames([LLMMessagesFrame(messages)])

    @transport.event_handler("on_participant_left")
    async def on_participant_left(transport, participant, reason):
        await task.cancel()

    runner = PipelineRunner()
    await runner.run(task)


# ---------------------------------------------------------------------------
# Shared state
# ---------------------------------------------------------------------------

_bot_procs: dict[str, asyncio.Task] = {}
_daily_helper: DailyRESTHelper | None = None
_http_session: aiohttp.ClientSession | None = None


# ---------------------------------------------------------------------------
# Lifespan
# ---------------------------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    global _daily_helper, _http_session
    _http_session = aiohttp.ClientSession()
    _daily_helper = DailyRESTHelper(
        daily_api_key=os.environ["DAILY_API_KEY"],
        daily_api_url=os.getenv("DAILY_API_URL", "https://api.daily.co/v1"),
        aiohttp_session=_http_session,
    )
    yield
    await _http_session.close()


# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------

app = FastAPI(lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.post("/api/calendar-bot/start")
async def start():
    room_url, bot_token, user_token = await create_room_with_tokens(_daily_helper)
    _bot_procs[room_url] = asyncio.create_task(run_bot(room_url, bot_token))
    return JSONResponse({"room_url": room_url, "token": user_token})


@app.post("/api/calendar-bot/stop")
async def stop(room_url: str):
    task = _bot_procs.pop(room_url, None)
    if task:
        task.cancel()
    await delete_room(_daily_helper, room_url)
    return JSONResponse({"stopped": True})
