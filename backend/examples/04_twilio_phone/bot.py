"""Example 04 — Twilio Phone Call

Goal: Show that Pipecat works over PSTN — a regular phone call, no app required.
The backend makes an outbound call via Twilio. When the callee picks up, Twilio
opens a Media Streams WebSocket to our server. Pipecat receives the caller's audio,
runs STT → LLM → TTS, and sends TTS audio back to Twilio.

The live transcript appears on the web dashboard via the same Firebase observer
pattern used in Example 03.

Data flow:
  Twilio (outbound call) → callee picks up → Twilio Media Streams WebSocket
      │  sends mulaw audio events  →  FastAPI WS /api/phone-bot/ws/{session_id}
      │                             ←  Pipecat sends mulaw TTS audio back
      ▼
  TwilioFrameSerializer.deserialize()  →  InputAudioRawFrame (PCM)
      │
      ▼  OpenAI STT → text
      │
      ▼  OpenAI LLM (GPT-4o)
      │
      ▼  Cartesia TTS → AudioRawFrame (PCM)
      │
      ▼  TwilioFrameSerializer.serialize()  →  mulaw JSON → Twilio → callee speaker
      │
      ▼  FirebaseTranscriptObserver → Firebase Realtime DB → web dashboard
"""

import os
from datetime import datetime, timezone

from dotenv import load_dotenv
from loguru import logger

from observers.firebase_observer import FirebaseTranscriptObserver, init_firebase, get_session_ref
from tools.google_calendar import get_upcoming_events, create_event, CALENDAR_TOOLS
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
from pipecat.transports.websocket.fastapi import (
    FastAPIWebsocketParams,
    FastAPIWebsocketTransport,
)

load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), "../../../.env"))


async def run_phone_bot(websocket, session_id: str, stream_sid: str, call_sid: str):
    """Run the Pipecat pipeline for one Twilio phone call session.

    Args:
        websocket: FastAPI WebSocket — Twilio Media Streams has connected to us.
        session_id: Firebase session ID for the transcript.
        stream_sid: Twilio Media Stream SID (needed for the serializer).
        call_sid: Twilio Call SID (needed for auto hang-up).
    """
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
            "content": "The phone call just connected. Please greet the caller warmly and ask how you can help.",
        })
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
