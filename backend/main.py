import asyncio
import os
import socket
import sys
import uuid
from contextlib import asynccontextmanager

import aiohttp
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from firebase_admin import db
from loguru import logger
from pipecat.audio.vad.silero import SileroVADAnalyzer
from pipecat.audio.vad.vad_analyzer import VADParams
from pipecat.frames.frames import (LLMMessagesFrame)
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.runner import PipelineRunner
from pipecat.pipeline.task import PipelineParams, PipelineTask
from pipecat.processors.aggregators.openai_llm_context import OpenAILLMContext
from pipecat.serializers.protobuf import ProtobufFrameSerializer
from pipecat.services.cartesia.tts import CartesiaTTSService
from pipecat.services.openai.llm import OpenAILLMService
from pipecat.services.openai.stt import OpenAISTTService
from pipecat.transports.websocket.server import WebsocketServerParams, WebsocketServerTransport

from backend.api.firebase_observer import FirebaseTranscriptObserver, init_firebase
from backend.api.google_calendar import get_upcoming_events, create_event, CALENDAR_TOOLS

load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), "../.env"))

logger.remove(0)
logger.add(sys.stderr, level="DEBUG")

_WS_PORT = int(os.getenv("WS_BOT_PORT", "8765"))
_WS_SESSION_ID: str = uuid.uuid4().hex
_ws_task: asyncio.Task | None = None
_http_session: aiohttp.ClientSession | None = None


def _lan_ip() -> str:
    if host := os.getenv("WS_BOT_HOST"):
        return host
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"


async def run_bot(host: str, port: int, session_id: str):
    init_firebase()

    session_ref = db.reference(f"sessions/{session_id}")
    session_ref.child("status").set("active")

    observer = FirebaseTranscriptObserver(session_ref)

    transport = WebsocketServerTransport(
        host=host,
        port=port,
        params=WebsocketServerParams(
            audio_in_enabled=True,
            audio_out_enabled=True,
            add_wav_header=True,
            vad_enabled=True,
            vad_analyzer=SileroVADAnalyzer(params=VADParams(stop_secs=0.8)),
            serializer=ProtobufFrameSerializer(),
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
                "You are a helpful voice assistant in a mobile app. "
                "You have access to the user's Google Calendar — you can fetch upcoming events and create new events. "
                "Keep replies short — one or two sentences. "
                "You are in a live voice conversation, so avoid lists or markdown."
            ),
        }
    ]

    context = OpenAILLMContext(messages, CALENDAR_TOOLS)
    context_aggregator = llm.create_context_aggregator(context)

    pipeline = Pipeline([
        transport.input(),
        stt,
        context_aggregator.user(),
        llm,
        tts,
        transport.output(),
        context_aggregator.assistant(),
    ])

    task = PipelineTask(
        pipeline,
        params=PipelineParams(allow_interruptions=True),
        observers=[observer],
    )

    @transport.event_handler("on_client_connected")
    async def on_client_connected(transport, websocket):
        messages.append({"role": "user", "content": 'Say: "Hi! I\'m connected over WebSocket. What can I help you with?"'})
        await task.queue_frames([LLMMessagesFrame(messages)])

    @transport.event_handler("on_client_disconnected")
    async def on_client_disconnected(transport, websocket):
        session_ref.child("status").set("ended")
        await task.cancel()

    runner = PipelineRunner()
    await runner.run(task)


async def _stop_ws_bot():
    global _ws_task
    if _ws_task and not _ws_task.done():
        _ws_task.cancel()
        try:
            await _ws_task
        except (asyncio.CancelledError, Exception):
            pass
        _ws_task = None
    # Give the OS a moment to release the port after the task exits.
    for _ in range(10):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if s.connect_ex(("127.0.0.1", _WS_PORT)) != 0:
                break
        await asyncio.sleep(0.2)


def _start_ws_bot():
    global _ws_task, _WS_SESSION_ID

    async def _restart():
        await _stop_ws_bot()
        global _WS_SESSION_ID
        _WS_SESSION_ID = uuid.uuid4().hex
        global _ws_task
        _ws_task = asyncio.create_task(run_bot("0.0.0.0", _WS_PORT, _WS_SESSION_ID))

    asyncio.create_task(_restart())


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _http_session
    _http_session = aiohttp.ClientSession()
    _start_ws_bot()
    yield
    await _stop_ws_bot()
    await _http_session.close()


app = FastAPI(lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/websocket-bot/info")
async def info():
    return JSONResponse({
        "ws_url": f"ws://{_lan_ip()}:{_WS_PORT}",
        "session_id": _WS_SESSION_ID,
    })


@app.post("/api/websocket-bot/reset")
async def reset():
    _start_ws_bot()
    return JSONResponse({
        "ws_url": f"ws://{_lan_ip()}:{_WS_PORT}",
        "session_id": _WS_SESSION_ID,
    })
