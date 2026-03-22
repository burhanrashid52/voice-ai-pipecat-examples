"""Example 06 — Recall.ai Meeting Bot

Goal: Show how to integrate Recall.ai with Pipecat using a custom serializer.

Recall.ai pushes meeting audio to our FastAPI WebSocket endpoint as JSON events.
We use a custom RecallFrameSerializer to decode those events into InputAudioRawFrame
objects that Pipecat's STT service can process. The transcript is pushed to Firebase
Realtime DB via the same observer pattern as Examples 03 and 05.

Audio output: we do NOT send audio back to the meeting. If a WebSocket client is
listening on the output, it will receive TTS audio frames. If nobody is listening,
they are silently dropped. The main showcase here is:
  - Custom serializer/deserializer for a third-party transport (Recall)
  - Hearing meeting audio → STT → LLM → live transcript on the web UI

Data flow:
  Recall.ai bot (in Zoom / Google Meet / Teams)
      │  pushes audio_mixed_raw.data JSON events TO our WebSocket endpoint
      ▼
  FastAPI  WS /api/06/ws/{session_id}
      │
      ▼  RecallFrameSerializer.deserialize()
  InputAudioRawFrame  (16 kHz mono PCM)
      │
      ▼
  OpenAI STT (Whisper) → text
      │
      ▼
  OpenAI LLM (GPT-4o) → reply text
      │
      ▼
  Cartesia TTS → audio (dropped if no client is listening)
      │
      ▼
  FirebaseTranscriptObserver → Firebase Realtime DB
      │
      ▼
  Web App transcript panel (same as Examples 03 & 05)
"""

import json
import os

from dotenv import load_dotenv
from loguru import logger

from pipecat.frames.frames import InputAudioRawFrame
from observers.firebase_observer import FirebaseTranscriptObserver, init_firebase, get_session_ref
from tools.google_calendar import get_upcoming_events, create_event, CALENDAR_TOOLS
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
from pipecat.transports.websocket.fastapi import (
    FastAPIWebsocketParams,
    FastAPIWebsocketTransport,
)

load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), "../../../.env"))

try:
    logger.remove(0)
except ValueError:
    pass
logger.add(__import__("sys").stderr, level="DEBUG")


# ---------------------------------------------------------------------------
# Recall frame serializer
#
# Recall sends JSON messages:
#   { "event": "audio_mixed_raw.data",
#     "data": { "data": { "buffer": "<base64 16kHz mono PCM>" } } }
#
# We decode the buffer into an InputAudioRawFrame so Pipecat's STT can process it.
# serialize() returns None — we don't send audio back over this WebSocket.
# ---------------------------------------------------------------------------

import base64


class RecallFrameSerializer(FrameSerializer):
    """Deserializes Recall's audio_mixed_raw.data events into InputAudioRawFrame.

    This is the key showcase of Example 06: a custom serializer bridges
    a third-party audio source (Recall.ai) into the standard Pipecat frame
    system, with no changes to the rest of the pipeline.
    """

    SAMPLE_RATE = 16000
    CHANNELS = 1

    async def serialize(self, frame) -> str | bytes | None:
        # Encode outgoing TTS audio frames as JSON so any listening WebSocket
        # client can consume and play them. If nobody is listening, the frame
        # is silently dropped by the transport — that's fine.
        if not isinstance(frame, InputAudioRawFrame):
            return None
        b64 = base64.b64encode(frame.audio).decode("ascii")
        return json.dumps({
            "event": "audio_output.data",
            "data": {
                "buffer": b64,
                "sample_rate": frame.sample_rate,
                "num_channels": frame.num_channels,
            },
        })

    async def deserialize(self, data: str | bytes) -> "Frame | None":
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
        return InputAudioRawFrame(
            audio=pcm_bytes,
            sample_rate=self.SAMPLE_RATE,
            num_channels=self.CHANNELS,
        )


# ---------------------------------------------------------------------------
# Main entry point — called by app.py for each Recall WebSocket connection
# ---------------------------------------------------------------------------

async def run_recall_bot(websocket, session_id: str):
    """Run the Pipecat pipeline for one Recall session.

    Args:
        websocket: FastAPI WebSocket object — Recall has connected to us.
        session_id: Firebase session ID for the transcript.
    """
    init_firebase()

    session_ref = get_session_ref(session_id)
    session_ref.child("status").set("active")

    observer = FirebaseTranscriptObserver(session_ref)

    from pipecat.audio.vad.silero import SileroVADAnalyzer
    from pipecat.audio.vad.vad_analyzer import VADParams

    transport = FastAPIWebsocketTransport(
        websocket=websocket,
        params=FastAPIWebsocketParams(
            audio_in_enabled=True,
            audio_out_enabled=True,  # TTS plays if a client is listening; dropped if not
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

    @transport.event_handler("on_client_disconnected")
    async def on_client_disconnected(transport, websocket):
        session_ref.child("status").set("ended")
        await task.cancel()

    try:
        runner = PipelineRunner()
        await runner.run(task)
    finally:
        session_ref.child("status").set("ended")
