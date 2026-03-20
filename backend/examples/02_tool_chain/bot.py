import argparse
import asyncio
import json
import os
import sys
from datetime import datetime, timedelta, timezone

from dotenv import load_dotenv
from google.oauth2 import service_account
from googleapiclient.discovery import build
from loguru import logger

from pipecat.audio.vad.silero import SileroVADAnalyzer
from pipecat.audio.vad.vad_analyzer import VADParams
from pipecat.frames.frames import LLMMessagesFrame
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

SCOPES = ["https://www.googleapis.com/auth/calendar"]


def _get_calendar_service():
    """Build a Google Calendar API service from the service account credentials."""
    creds_json = os.environ["GOOGLE_CALENDAR_CREDENTIALS"]
    creds_info = json.loads(creds_json)
    creds = service_account.Credentials.from_service_account_info(
        creds_info, scopes=SCOPES
    )
    return build("calendar", "v3", credentials=creds)


def _calendar_id() -> str:
    return os.environ.get("GOOGLE_CALENDAR_ID", "primary")


async def get_upcoming_events(params: FunctionCallParams) -> None:
    """Fetch upcoming calendar events."""
    max_results = int(params.arguments.get("max_results", 5))
    now = datetime.now(timezone.utc).isoformat()

    service = _get_calendar_service()
    result = (
        service.events()
        .list(
            calendarId=_calendar_id(),
            timeMin=now,
            maxResults=max_results,
            singleEvents=True,
            orderBy="startTime",
        )
        .execute()
    )

    events = result.get("items", [])
    if not events:
        await params.result_callback([{"message": "No upcoming events found."}])
        return

    summaries = []
    for e in events:
        start = e["start"].get("dateTime", e["start"].get("date", "unknown"))
        summaries.append({"summary": e.get("summary", "(no title)"), "start": start})
    await params.result_callback(summaries)


async def create_event(params: FunctionCallParams) -> None:
    """Create a calendar event."""
    summary = params.arguments["summary"]
    start_time = params.arguments["start_time"]
    duration_minutes = int(params.arguments.get("duration_minutes", 60))

    start_dt = datetime.fromisoformat(start_time)
    end_dt = start_dt + timedelta(minutes=duration_minutes)

    event_body = {
        "summary": summary,
        "start": {"dateTime": start_dt.isoformat(), "timeZone": "UTC"},
        "end": {"dateTime": end_dt.isoformat(), "timeZone": "UTC"},
    }

    service = _get_calendar_service()
    created = (
        service.events().insert(calendarId=_calendar_id(), body=event_body).execute()
    )
    await params.result_callback({
        "message": f"Event '{created.get('summary')}' created.",
        "event_id": created.get("id"),
        "start": created["start"].get("dateTime"),
    })


async def main(room_url: str, token: str):
    transport = DailyTransport(
        room_url,
        token,
        "CalendarBot",
        DailyParams(
            audio_in_enabled=True,
            audio_out_enabled=True,
            vad_enabled=True,
            vad_analyzer=SileroVADAnalyzer(params=VADParams(stop_secs=0.8)),
        ),
    )

    stt = OpenAISTTService(api_key=os.environ["OPENAI_API_KEY"])

    llm = OpenAILLMService(api_key=os.environ["OPENAI_API_KEY"], model="gpt-4o")

    # Register tool functions on the LLM service
    llm.register_function("get_upcoming_events", get_upcoming_events)
    llm.register_function("create_event", create_event)

    tts = CartesiaTTSService(
        api_key=os.environ["CARTESIA_API_KEY"],
        voice_id=os.environ.get("CARTESIA_VOICE_ID", "79a125e8-cd45-4c13-8a67-188112f4dd22"),
    )

    tools = [
        {
            "type": "function",
            "function": {
                "name": "get_upcoming_events",
                "description": "Fetch the user's upcoming Google Calendar events.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "max_results": {
                            "type": "integer",
                            "description": "Maximum number of events to return (default 5).",
                        }
                    },
                    "required": [],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "create_event",
                "description": "Create a new event on the user's Google Calendar.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "summary": {
                            "type": "string",
                            "description": "Title / summary of the event.",
                        },
                        "start_time": {
                            "type": "string",
                            "description": "Start time in ISO 8601 format, e.g. 2025-06-15T15:00:00+00:00.",
                        },
                        "duration_minutes": {
                            "type": "integer",
                            "description": "Duration of the event in minutes (default 60).",
                        },
                    },
                    "required": ["summary", "start_time"],
                },
            },
        },
    ]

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

    context = OpenAILLMContext(messages, tools)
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
        messages.append(
            {
                "role": "user",
                "content": "Please greet the user and let them know you can help with their calendar.",
            }
        )
        await task.queue_frames([LLMMessagesFrame(messages)])

    @transport.event_handler("on_participant_left")
    async def on_participant_left(transport, participant, reason):
        await task.cancel()

    runner = PipelineRunner()
    await runner.run(task)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Pipecat Calendar Tool Bot")
    parser.add_argument("-u", "--url", required=True, help="Daily room URL")
    parser.add_argument("-t", "--token", required=True, help="Daily meeting token")
    args = parser.parse_args()

    asyncio.run(main(args.url, args.token))
