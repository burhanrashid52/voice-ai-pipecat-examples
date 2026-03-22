import asyncio
import json
import os
import sys
import time

import firebase_admin
from dotenv import load_dotenv
from firebase_admin import credentials, db
from loguru import logger

from pipecat.audio.vad.silero import SileroVADAnalyzer
from pipecat.audio.vad.vad_analyzer import VADParams
from pipecat.frames.frames import (
    LLMFullResponseEndFrame,
    LLMFullResponseStartFrame,
    LLMMessagesFrame,
    LLMTextFrame,
    TranscriptionFrame,
    UserStoppedSpeakingFrame,
)
from pipecat.observers.base_observer import BaseObserver, FramePushed
from tools.google_calendar import get_upcoming_events, create_event, CALENDAR_TOOLS
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.runner import PipelineRunner
from pipecat.pipeline.task import PipelineParams, PipelineTask
from pipecat.processors.aggregators.openai_llm_context import OpenAILLMContext
from pipecat.serializers.protobuf import ProtobufFrameSerializer
from pipecat.services.cartesia.tts import CartesiaTTSService
from pipecat.services.openai.llm import OpenAILLMService
from pipecat.services.openai.stt import OpenAISTTService
from pipecat.transports.websocket.server import WebsocketServerParams, WebsocketServerTransport

load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), "../../../.env"))

logger.remove(0)
logger.add(sys.stderr, level="DEBUG")


# ---------------------------------------------------------------------------
# Firebase observer — same pattern as Example 03
# ---------------------------------------------------------------------------

class FirebaseTranscriptObserver(BaseObserver):
    """Captures user utterances and bot replies → Firebase Realtime DB."""

    def __init__(self, session_ref, **kwargs):
        super().__init__(**kwargs)
        self._session_ref = session_ref
        self._bot_text_buffer: list[str] = []
        self._user_text_buffer: list[str] = []

    async def on_push_frame(self, data: FramePushed):
        frame = data.frame

        if isinstance(frame, TranscriptionFrame) and frame.finalized:
            text = frame.text.strip()
            if text:
                self._user_text_buffer.append(text)

        elif isinstance(frame, UserStoppedSpeakingFrame):
            if self._user_text_buffer:
                self._write_message("user", " ".join(self._user_text_buffer))
                self._user_text_buffer = []

        elif isinstance(frame, LLMFullResponseStartFrame):
            self._bot_text_buffer = []

        elif isinstance(frame, LLMTextFrame):
            self._bot_text_buffer.append(frame.text)

        elif isinstance(frame, LLMFullResponseEndFrame):
            full_text = "".join(self._bot_text_buffer).strip()
            if full_text:
                self._write_message("assistant", full_text)
            self._bot_text_buffer = []

    def _write_message(self, role: str, text: str):
        try:
            self._session_ref.child("messages").push({
                "role": role,
                "text": text,
                "ts": int(time.time() * 1000),
            })
        except Exception as e:
            logger.warning(f"Firebase write failed: {e}")


# ---------------------------------------------------------------------------
# Firebase init
# ---------------------------------------------------------------------------

def _init_firebase():
    if firebase_admin._apps:
        return
    service_account_json = os.environ.get("FIREBASE_SERVICE_ACCOUNT")
    if not service_account_json:
        raise RuntimeError("FIREBASE_SERVICE_ACCOUNT env var is not set")
    database_url = os.environ.get("VITE_FIREBASE_DATABASE_URL")
    if not database_url:
        raise RuntimeError("VITE_FIREBASE_DATABASE_URL env var is not set")
    cred = credentials.Certificate(json.loads(service_account_json))
    firebase_admin.initialize_app(cred, {"databaseURL": database_url})


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

async def run_bot(host: str, port: int, session_id: str):
    _init_firebase()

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

    task = PipelineTask(
        pipeline,
        params=PipelineParams(allow_interruptions=True),
        observers=[observer],
    )

    @transport.event_handler("on_client_connected")
    async def on_client_connected(transport, websocket):
        messages.append({
            "role": "user",
            "content": 'Say: "Hi! I\'m connected over WebSocket. What can I help you with?"',
        })
        await task.queue_frames([LLMMessagesFrame(messages)])

    @transport.event_handler("on_client_disconnected")
    async def on_client_disconnected(transport, websocket):
        session_ref.child("status").set("ended")
        await task.cancel()

    runner = PipelineRunner()
    await runner.run(task)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Pipecat WebSocket Bot (Example 05)")
    parser.add_argument("--host", default="0.0.0.0", help="WebSocket server host")
    parser.add_argument("-p", "--port", type=int, default=8765, help="WebSocket server port")
    parser.add_argument("-s", "--session-id", required=True, help="Firebase session ID")
    args = parser.parse_args()
    asyncio.run(run_bot(args.host, args.port, args.session_id))
