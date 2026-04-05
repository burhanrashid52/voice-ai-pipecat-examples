import asyncio
import json
import os
import sys
import uuid
from datetime import datetime, timezone

import aiohttp
from contextlib import asynccontextmanager
from dotenv import load_dotenv
from fastapi import FastAPI, Request, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from loguru import logger

from pipecat.audio.vad.silero import SileroVADAnalyzer
from pipecat.audio.vad.vad_analyzer import VADParams
from pipecat.frames.frames import LLMMessagesFrame
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.runner import PipelineRunner
from pipecat.pipeline.task import PipelineParams, PipelineTask
from pipecat.processors.aggregators.openai_llm_context import OpenAILLMContext
from pipecat.serializers.twilio import TwilioFrameSerializer
from pipecat.services.cartesia.tts import CartesiaTTSService
from pipecat.services.openai.llm import OpenAILLMService
from pipecat.services.openai.stt import OpenAISTTService
from pipecat.transports.websocket.fastapi import FastAPIWebsocketParams, FastAPIWebsocketTransport

from backend.api.twilio import make_call, hangup_call
from backend.api.google_calendar import get_upcoming_events, create_event, CALENDAR_TOOLS
from backend.api.firebase_observer import FirebaseTranscriptObserver, init_firebase, get_session_ref

load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), "../.env"))

logger.remove(0)
logger.add(sys.stderr, level="DEBUG")

_phone_sessions: dict[str, dict] = {}
_http_session: aiohttp.ClientSession | None = None


def _public_http_base() -> str:
    url = os.getenv("PUBLIC_BASE_URL") or os.getenv("PUBLIC_WS_BASE_URL", "http://localhost:7860")
    return url.replace("wss://", "https://").replace("ws://", "http://")


def _public_ws_base() -> str:
    url = os.getenv("PUBLIC_WS_BASE_URL", "ws://localhost:7860")
    return url.replace("https://", "wss://").replace("http://", "ws://")


async def run_phone_bot(websocket, session_id: str, stream_sid: str, call_sid: str):
    init_firebase()

    session_ref = get_session_ref(session_id)
    session_ref.child("status").set("active")

    observer = FirebaseTranscriptObserver(session_ref)

    serializer = TwilioFrameSerializer(
        stream_sid=stream_sid,
        call_sid=call_sid,
        account_sid=os.environ["TWILIO_ACCOUNT_SID"],
        auth_token=os.environ["TWILIO_AUTH_TOKEN"],
    )

    transport = FastAPIWebsocketTransport(
        websocket=websocket,
        params=FastAPIWebsocketParams(
            audio_in_enabled=True,
            audio_out_enabled=True,
            add_wav_header=False,
            vad_enabled=True,
            vad_analyzer=SileroVADAnalyzer(params=VADParams(stop_secs=0.8)),
            serializer=serializer,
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
                "You are a friendly voice assistant reached via a phone call with access to the user's Google Calendar. "
                "You can fetch upcoming events and create new events using the tools provided. "
                "Keep replies short — one or two sentences. "
                "When reporting events, read them naturally (e.g. 'You have a team standup at 10am'). "
                "When asked to create an event, confirm what you created. "
                "You are in a live phone conversation, so avoid lists or markdown. "
                f"Today's date and time (UTC): {datetime.now(timezone.utc).strftime('%A, %B %d, %Y at %H:%M UTC')}."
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
        messages.append({"role": "user", "content": "The phone call just connected. Please greet the caller warmly and ask how you can help."})
        await task.queue_frames([LLMMessagesFrame(messages)])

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


@app.post("/api/phone-bot/call")
async def call(to: str):
    from_number = os.environ.get("TWILIO_PHONE_NUMBER")
    if not (os.environ.get("TWILIO_ACCOUNT_SID") and os.environ.get("TWILIO_AUTH_TOKEN") and from_number):
        return JSONResponse({"error": "TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, and TWILIO_PHONE_NUMBER must be set"}, status_code=500)

    session_id = uuid.uuid4().hex
    twiml_url = f"{_public_http_base()}/api/phone-bot/twiml?session_id={session_id}"

    try:
        result = await make_call(to, from_number, twiml_url)
    except RuntimeError as e:
        body = e.args[0]
        return JSONResponse({"error": body.get("message", "Twilio error"), "twilio": body}, status_code=400)

    call_sid = result["sid"]
    _phone_sessions[session_id] = {"call_sid": call_sid, "pipeline_task": None}
    return JSONResponse({"session_id": session_id, "call_sid": call_sid})


@app.post("/api/phone-bot/twiml")
@app.get("/api/phone-bot/twiml")
async def twiml(request: Request, session_id: str):
    ws_url = f"{_public_ws_base()}/api/phone-bot/ws/{session_id}"
    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<Response>
  <Connect>
    <Stream url="{ws_url}" />
  </Connect>
</Response>"""
    return Response(content=xml, media_type="application/xml")


@app.websocket("/api/phone-bot/ws/{session_id}")
async def phone_ws(websocket: WebSocket, session_id: str):
    await websocket.accept()

    session = _phone_sessions.get(session_id)
    if session is None:
        await websocket.close(code=1008, reason="Unknown session_id")
        return

    call_sid = session["call_sid"]
    stream_sid = None

    async for raw in websocket.iter_text():
        msg = json.loads(raw)
        if msg.get("event") == "start":
            stream_sid = msg["start"]["streamSid"]
            break

    if not stream_sid:
        await websocket.close(code=1011, reason="No start event received")
        return

    task = asyncio.create_task(run_phone_bot(websocket, session_id, stream_sid, call_sid))
    session["pipeline_task"] = task

    try:
        await task
    except asyncio.CancelledError:
        pass
    finally:
        _phone_sessions.pop(session_id, None)


@app.post("/api/phone-bot/stop")
async def stop(session_id: str):
    session = _phone_sessions.pop(session_id, None)
    if session:
        task = session.get("pipeline_task")
        if task and not task.done():
            task.cancel()
        call_sid = session.get("call_sid")
        if call_sid:
            await hangup_call(call_sid)
    return JSONResponse({"stopped": True})
