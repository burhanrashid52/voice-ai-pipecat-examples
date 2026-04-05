import json
import os
from datetime import datetime, timedelta, timezone

from google.oauth2 import service_account
from googleapiclient.discovery import build

from pipecat.services.llm_service import FunctionCallParams

SCOPES = ["https://www.googleapis.com/auth/calendar"]


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _get_calendar_service():
    creds_json = os.environ["GOOGLE_CALENDAR_CREDENTIALS"]
    creds_info = json.loads(creds_json)
    creds = service_account.Credentials.from_service_account_info(creds_info, scopes=SCOPES)
    return build("calendar", "v3", credentials=creds)


def _calendar_id() -> str:
    return os.environ.get("GOOGLE_CALENDAR_ID", "primary")


# ---------------------------------------------------------------------------
# Tool functions
# ---------------------------------------------------------------------------

async def get_upcoming_events(params: FunctionCallParams) -> None:
    """Fetch upcoming Google Calendar events and return them as a list."""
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
    """Create a new event on the user's Google Calendar."""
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
    created = service.events().insert(calendarId=_calendar_id(), body=event_body).execute()
    await params.result_callback({
        "message": f"Event '{created.get('summary')}' created.",
        "event_id": created.get("id"),
        "start": created["start"].get("dateTime"),
    })


# ---------------------------------------------------------------------------
# Tool list — pass directly into OpenAILLMContext(messages, CALENDAR_TOOLS)
# ---------------------------------------------------------------------------

CALENDAR_TOOLS = [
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
                    "summary": {"type": "string", "description": "Title of the event."},
                    "start_time": {
                        "type": "string",
                        "description": "Start time in ISO 8601 format.",
                    },
                    "duration_minutes": {
                        "type": "integer",
                        "description": "Duration in minutes (default 60).",
                    },
                },
                "required": ["summary", "start_time"],
            },
        },
    },
]
