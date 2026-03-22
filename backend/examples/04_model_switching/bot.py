import asyncio
import os
import sys

from dotenv import load_dotenv
from loguru import logger

from pipecat.audio.vad.silero import SileroVADAnalyzer
from pipecat.audio.vad.vad_analyzer import VADParams
from pipecat.frames.frames import LLMMessagesFrame
from tools.google_calendar import get_upcoming_events, create_event, CALENDAR_TOOLS
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.runner import PipelineRunner
from pipecat.pipeline.task import PipelineParams, PipelineTask
from pipecat.processors.aggregators.openai_llm_context import OpenAILLMContext
from pipecat.services.cartesia.tts import CartesiaTTSService
from pipecat.services.openai.stt import OpenAISTTService
from pipecat.transports.daily.transport import DailyParams, DailyTransport

load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), "../../../.env"))

logger.remove(0)
logger.add(sys.stderr, level="DEBUG")

# ---------------------------------------------------------------------------
# LLM provider factory
# ---------------------------------------------------------------------------

SUPPORTED_MODELS = {
    # OpenAI
    "gpt-4o": "openai",
    "gpt-4o-mini": "openai",
    # Google Gemini
    "gemini-2.0-flash": "google",
    "gemini-1.5-pro": "google",
    # Anthropic Claude
    "claude-sonnet-4-6": "anthropic",
    "claude-haiku-4-5-20251001": "anthropic",
}


def _build_llm(model: str):
    """Instantiate the correct Pipecat LLM service based on the model name."""
    provider = SUPPORTED_MODELS.get(model)
    if provider is None:
        raise ValueError(
            f"Unsupported model '{model}'. Choose from: {', '.join(SUPPORTED_MODELS)}"
        )

    if provider == "openai":
        from pipecat.services.openai.llm import OpenAILLMService

        return OpenAILLMService(
            api_key=os.environ["OPENAI_API_KEY"],
            model=model,
        )

    if provider == "google":
        from pipecat.services.google.llm import GoogleLLMService

        return GoogleLLMService(
            api_key=os.environ["GOOGLE_API_KEY"],
            model=model,
        )

    if provider == "anthropic":
        from pipecat.services.anthropic.llm import AnthropicLLMService

        return AnthropicLLMService(
            api_key=os.environ["ANTHROPIC_API_KEY"],
            model=model,
        )

    raise ValueError(f"Unknown provider '{provider}'")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


async def run_bot(room_url: str, token: str, model: str):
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
    llm = _build_llm(model)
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
                f"Your name is {model}. You must always refer to yourself as {model} when asked. "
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

    task = PipelineTask(pipeline, params=PipelineParams(allow_interruptions=True))

    @transport.event_handler("on_first_participant_joined")
    async def on_first_participant_joined(transport, participant):
        await transport.capture_participant_transcription(participant["id"])
        messages.append({
            "role": "user",
            "content": f'Say: "Hi! I\'m {model}. What can I help you with?"',
        })
        await task.queue_frames([LLMMessagesFrame(messages)])

    @transport.event_handler("on_participant_left")
    async def on_participant_left(transport, participant, reason):
        await task.cancel()

    runner = PipelineRunner()
    await runner.run(task)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Pipecat Model-Switching Bot")
    parser.add_argument("-u", "--url", required=True, help="Daily room URL")
    parser.add_argument("-t", "--token", required=True, help="Daily meeting token")
    parser.add_argument(
        "-m",
        "--model",
        required=True,
        help=f"LLM model to use. Supported: {', '.join(SUPPORTED_MODELS)}",
    )
    args = parser.parse_args()
    asyncio.run(run_bot(args.url, args.token, args.model))
