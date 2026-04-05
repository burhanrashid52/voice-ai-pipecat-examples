import asyncio
import base64
import json
import os
import sys
import uuid

import aiohttp
from contextlib import asynccontextmanager
from dotenv import load_dotenv
from fastapi import FastAPI, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from loguru import logger

from pipecat.audio.vad.silero import SileroVADAnalyzer
from pipecat.audio.vad.vad_analyzer import VADParams
from pipecat.frames.frames import InputAudioRawFrame
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.runner import PipelineRunner
from pipecat.pipeline.task import PipelineParams, PipelineTask
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import (
    LLMContextAggregatorPair,
    LLMUserAggregatorParams,
)
from pipecat.serializers.base_serializer import FrameSerializer
from pipecat.services.cartesia.tts import CartesiaTTSService, CartesiaTTSSettings
from pipecat.services.openai.llm import OpenAILLMService
from pipecat.services.openai.base_llm import OpenAILLMSettings
from pipecat.services.openai.stt import OpenAISTTService
from pipecat.transports.websocket.fastapi import FastAPIWebsocketParams, FastAPIWebsocketTransport

from backend.api.recall import send_bot_to_meeting, get_bot_status, remove_bot
from backend.api.google_calendar import get_upcoming_events, create_event, CALENDAR_TOOLS
from backend.api.firebase_observer import FirebaseTranscriptObserver, init_firebase, get_session_ref

load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), "../.env"))

logger.remove(0)
logger.add(sys.stderr, level="DEBUG")

_recall_sessions: dict[str, dict] = {}
_http_session: aiohttp.ClientSession | None = None


class RecallFrameSerializer(FrameSerializer):
    SAMPLE_RATE = 16000
    CHANNELS = 1

    async def serialize(self, frame) -> str | bytes | None:
        if not isinstance(frame, InputAudioRawFrame):
            return None
        b64 = base64.b64encode(frame.audio).decode("ascii")
        return json.dumps({"event": "audio_output.data", "data": {"buffer": b64, "sample_rate": frame.sample_rate, "num_channels": frame.num_channels}})

    async def deserialize(self, data: str | bytes):
        try:
            msg = json.loads(data)
        except (json.JSONDecodeError, TypeError):
            return None
        if msg.get("event") != "audio_mixed_raw.data":
            return None
        try:
            b64_buffer = msg["data"]["data"]["buffer"]
        except (KeyError, TypeError):
            return None
        pcm_bytes = base64.b64decode(b64_buffer)
        return InputAudioRawFrame(audio=pcm_bytes, sample_rate=self.SAMPLE_RATE, num_channels=self.CHANNELS)


async def run_recall_bot(websocket, session_id: str):
    init_firebase()

    session_ref = get_session_ref(session_id)
    session_ref.child("status").set("active")

    observer = FirebaseTranscriptObserver(session_ref)

    transport = FastAPIWebsocketTransport(
        websocket=websocket,
        params=FastAPIWebsocketParams(
            audio_in_enabled=True,
            audio_out_enabled=True,
            add_wav_header=False,
            serializer=RecallFrameSerializer(),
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

    messages = [
        {
            "role": "system",
            "content": (
                "You are a helpful AI assistant monitoring a meeting via Recall.ai. "
                "You have access to Google Calendar — you can fetch upcoming events and create new events. "
                "When participants ask a question or address you, respond concisely — "
                "one or two sentences. Avoid lists or markdown."
            ),
        }
    ]

    context = LLMContext(messages=messages, tools=CALENDAR_TOOLS)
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

    task = PipelineTask(
        pipeline,
        params=PipelineParams(allow_interruptions=True),
        observers=[observer],
    )

    @transport.event_handler("on_client_disconnected")
    async def on_client_disconnected(transport, websocket):
        session_ref.child("status").set("ended")
        await task.cancel()

    try:
        runner = PipelineRunner()
        await runner.run(task)
    finally:
        session_ref.child("status").set("ended")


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


def _our_ws_base() -> str:
    return os.getenv("PUBLIC_WS_BASE_URL", "ws://localhost:7860")


@app.post("/api/meeting-bot/start")
async def start(meeting_url: str, recall_bot_name: str = "PipecatBot"):
    recall_api_key = os.environ.get("RECALLAI_API_KEY")
    if not recall_api_key:
        return JSONResponse({"error": "RECALLAI_API_KEY is not set"}, status_code=500)

    session_id = uuid.uuid4().hex
    ws_url = f"{_our_ws_base()}/api/meeting-bot/ws/{session_id}"

    try:
        recall_bot = await send_bot_to_meeting(_http_session, meeting_url, ws_url, recall_bot_name)
    except RuntimeError as e:
        return JSONResponse({"error": str(e)}, status_code=502)

    recall_bot_id = recall_bot["id"]
    _recall_sessions[recall_bot_id] = {"session_id": session_id, "pipeline_task": None}
    return JSONResponse({"recall_bot_id": recall_bot_id, "session_id": session_id})


@app.get("/api/meeting-bot/status/{recall_bot_id}")
async def status(recall_bot_id: str):
    try:
        bot_data = await get_bot_status(_http_session, recall_bot_id)
    except RuntimeError as e:
        return JSONResponse({"error": str(e)}, status_code=502)

    status_changes = bot_data.get("status_changes") or []
    current_status = status_changes[-1].get("code", "unknown") if status_changes else "unknown"
    session = _recall_sessions.get(recall_bot_id, {})

    return JSONResponse({
        "status": current_status,
        "session_id": session.get("session_id"),
        "in_call": current_status in ("in_call_not_recording", "in_call_recording", "recording"),
    })


@app.post("/api/meeting-bot/stop")
async def stop(recall_bot_id: str):
    session = _recall_sessions.pop(recall_bot_id, None)
    if session:
        task = session.get("pipeline_task")
        if task and not task.done():
            task.cancel()
    await remove_bot(_http_session, recall_bot_id)
    return JSONResponse({"stopped": True})


@app.websocket("/api/meeting-bot/ws/{session_id}")
async def recall_audio_ws(websocket: WebSocket, session_id: str):
    await websocket.accept()
    session = next((s for s in _recall_sessions.values() if s["session_id"] == session_id), None)
    if session is None:
        await websocket.close(code=1008, reason="Unknown session_id")
        return
    await run_recall_bot(websocket, session_id)
