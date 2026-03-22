import asyncio
import os
import sys
from datetime import datetime, timezone

from dotenv import load_dotenv
from loguru import logger

from pipecat.audio.vad.silero import SileroVADAnalyzer
from pipecat.audio.vad.vad_analyzer import VADParams
from pipecat.frames.frames import LLMMessagesFrame
from observers.firebase_observer import FirebaseTranscriptObserver, init_firebase, get_session_ref
from tools.google_calendar import get_upcoming_events, create_event, CALENDAR_TOOLS
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.runner import PipelineRunner
from pipecat.pipeline.task import PipelineParams, PipelineTask
from pipecat.processors.aggregators.openai_llm_context import OpenAILLMContext
from pipecat.services.cartesia.tts import CartesiaTTSService
from pipecat.services.llm_service import FunctionCallParams
from pipecat.services.openai.llm import OpenAILLMService
from pipecat.services.openai.stt import OpenAISTTService
from pipecat.transports.daily.transport import DailyParams, DailyTransport

load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), "../../../.env"))

logger.remove(0)
logger.add(sys.stderr, level="DEBUG")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

async def run_bot(room_url: str, token: str, session_id: str):
    init_firebase()

    session_ref = get_session_ref(session_id)
    session_ref.child("status").set("active")

    observer = FirebaseTranscriptObserver(session_ref)

    transport = DailyTransport(
        room_url,
        token,
        "DemoBot",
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

    # Wrap tool functions to also push results to Firebase
    async def get_upcoming_events_tracked(params: FunctionCallParams) -> None:
        await get_upcoming_events(params)
        observer.write_tool_result("get_upcoming_events", params.arguments)

    async def create_event_tracked(params: FunctionCallParams) -> None:
        await create_event(params)
        observer.write_tool_result("create_event", params.arguments)

    llm.register_function("get_upcoming_events", get_upcoming_events_tracked)
    llm.register_function("create_event", create_event_tracked)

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

    task = PipelineTask(
        pipeline,
        params=PipelineParams(allow_interruptions=True),
        observers=[observer],
    )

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
        session_ref.child("status").set("ended")
        await task.cancel()

    runner = PipelineRunner()
    await runner.run(task)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Pipecat Observers + Firebase Bot")
    parser.add_argument("-u", "--url", required=True, help="Daily room URL")
    parser.add_argument("-t", "--token", required=True, help="Daily meeting token")
    parser.add_argument("-s", "--session-id", required=True, help="Firebase session ID")
    args = parser.parse_args()
    asyncio.run(run_bot(args.url, args.token, args.session_id))
