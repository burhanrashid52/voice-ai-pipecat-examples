import asyncio
import os
import sys

import aiohttp
from contextlib import asynccontextmanager
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from loguru import logger

from pipecat.audio.vad.silero import SileroVADAnalyzer
from pipecat.audio.vad.vad_analyzer import VADParams
from pipecat.frames.frames import LLMRunFrame
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.runner import PipelineRunner
from pipecat.pipeline.task import PipelineParams, PipelineTask
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import (
    LLMContextAggregatorPair,
    LLMUserAggregatorParams,
)
from pipecat.services.cartesia.tts import CartesiaTTSService, CartesiaTTSSettings
from pipecat.services.openai.llm import OpenAILLMService
from pipecat.services.openai.base_llm import OpenAILLMSettings
from pipecat.services.openai.stt import OpenAISTTService
from pipecat.transports.tavus.transport import TavusParams, TavusTransport

from backend.api.tavus import create_conversation, end_conversation
from backend.api.google_calendar import get_upcoming_events, create_event, CALENDAR_TOOLS

load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), "../.env"))

logger.remove(0)
logger.add(sys.stderr, level="DEBUG")

_bot_procs: dict[str, asyncio.Task] = {}
_http_session: aiohttp.ClientSession | None = None


async def run_bot(conversation_url: str):
    async with aiohttp.ClientSession() as session:
        transport = TavusTransport(
            bot_name="PipecatBot",
            api_key=os.environ["TAVUS_API_KEY"],
            replica_id=os.environ["TAVUS_REPLICA_ID"],
            persona_id=os.environ.get("TAVUS_PERSONA_ID", "pipecat-stream"),
            session=session,
            params=TavusParams(
                audio_in_enabled=True,
                audio_out_enabled=True,
                microphone_out_enabled=False,
            ),
        )

        stt = OpenAISTTService(api_key=os.environ["OPENAI_API_KEY"])
        llm = OpenAILLMService(
            api_key=os.environ["OPENAI_API_KEY"],
            settings=OpenAILLMSettings(model="gpt-4o"),
        )
        tts = CartesiaTTSService(
            api_key=os.environ["CARTESIA_API_KEY"],
            settings=CartesiaTTSSettings(
                voice=os.environ.get("CARTESIA_VOICE_ID", "79a125e8-cd45-4c13-8a67-188112f4dd22"),
            ),
        )

        llm.register_function("get_upcoming_events", get_upcoming_events)
        llm.register_function("create_event", create_event)

        context = LLMContext(tools=CALENDAR_TOOLS)
        context_aggregator = LLMContextAggregatorPair(
            context,
            user_params=LLMUserAggregatorParams(
                vad_analyzer=SileroVADAnalyzer(params=VADParams(stop_secs=0.8)),
            ),
        )

        pipeline = Pipeline([
            transport.input(),
            stt,
            context_aggregator.user(),
            llm,
            tts,
            transport.output(),
            context_aggregator.assistant(),
        ])

        task = PipelineTask(pipeline, params=PipelineParams(allow_interruptions=True))

        @transport.event_handler("on_client_connected")
        async def on_client_connected(transport, participant):
            logger.info("Client connected — starting conversation")
            context.add_message({"role": "system", "content": (
                "You are a friendly AI avatar powered by Tavus. "
                "You have access to the user's Google Calendar — you can fetch upcoming events and create new events. "
                "Keep replies concise — one or two sentences. "
                "You are in a live voice conversation, so avoid lists or markdown."
            )})
            context.add_message({"role": "user", "content": "Please greet the user warmly and introduce yourself as an AI avatar."})
            await task.queue_frames([LLMRunFrame()])

        @transport.event_handler("on_client_disconnected")
        async def on_client_disconnected(transport, participant):
            logger.info("Client disconnected — stopping")
            await task.cancel()

        runner = PipelineRunner()
        await runner.run(task)


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _http_session
    _http_session = aiohttp.ClientSession()
    yield
    await _http_session.close()


app = FastAPI(lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.post("/api/avatar-webrtc/start")
async def start():
    conversation_id, conversation_url = await create_conversation()
    _bot_procs[conversation_id] = asyncio.create_task(run_bot(conversation_url))
    return JSONResponse({"conversation_id": conversation_id, "conversation_url": conversation_url})


@app.post("/api/avatar-webrtc/stop")
async def stop(conversation_id: str):
    task = _bot_procs.pop(conversation_id, None)
    if task:
        task.cancel()
    await end_conversation(conversation_id)
    return JSONResponse({"stopped": True})
