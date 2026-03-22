"""Example 08 — Human Avatar with Tavus CVI (Custom WebRTC)

Same Pipecat pipeline as Example 07. The difference is entirely on the
frontend: instead of embedding the conversation_url in an <iframe>, the
web app uses @daily-co/daily-js to join the underlying Daily.co room
programmatically and renders the avatar's video track in a plain <video>
element.

Pipeline:
  TavusTransport.input()       ← user's voice from Tavus room
    → OpenAI STT
    → LLM context aggregator (user)
    → OpenAI LLM (GPT-4o)
    → Cartesia TTS
    → TavusTransport.output()  → audio to Tavus avatar for lip-sync
    → LLM context aggregator (assistant)
"""

import asyncio
import os
import sys

import aiohttp
from dotenv import load_dotenv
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
from tools.google_calendar import get_upcoming_events, create_event, CALENDAR_TOOLS

load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), "../../../.env"))

try:
    logger.remove(0)
except ValueError:
    pass
logger.add(sys.stderr, level="DEBUG")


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

        @transport.event_handler("on_client_connected")
        async def on_client_connected(transport, participant):
            logger.info("Client connected — starting conversation")
            context.add_message({
                "role": "system",
                "content": (
                    "You are a friendly AI avatar powered by Tavus. "
                    "You have access to the user's Google Calendar — you can fetch upcoming events and create new events. "
                    "Keep replies concise — one or two sentences. "
                    "You are in a live voice conversation, so avoid lists or markdown."
                ),
            })
            context.add_message({
                "role": "user",
                "content": "Please greet the user warmly and introduce yourself as an AI avatar.",
            })
            await task.queue_frames([LLMRunFrame()])

        @transport.event_handler("on_client_disconnected")
        async def on_client_disconnected(transport, participant):
            logger.info("Client disconnected — stopping")
            await task.cancel()

        runner = PipelineRunner()
        await runner.run(task)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Pipecat Tavus Avatar Bot (Example 08 — Custom WebRTC)")
    parser.add_argument("-c", "--conversation-url", required=True, help="Tavus conversation URL")
    args = parser.parse_args()
    asyncio.run(run_bot(args.conversation_url))
