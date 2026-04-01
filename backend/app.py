import asyncio
import importlib.util
import os
import sys
import uuid
from contextlib import asynccontextmanager

import aiohttp
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from loguru import logger

from pipecat.transports.daily.utils import DailyRESTHelper

load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), "../.env"))

logger.remove(0)
logger.add(sys.stderr, level="DEBUG")

# ---------------------------------------------------------------------------
# Shared state
# ---------------------------------------------------------------------------

# room_url / conversation_id -> asyncio.Task
_bot_procs: dict[str, asyncio.Task] = {}
_daily_helper: DailyRESTHelper | None = None
_http_session: aiohttp.ClientSession | None = None

# recall_bot_id -> { session_id, stop_event, pipeline_task }
_recall_sessions: dict[str, dict] = {}

# Example 04 — single always-on WebSocket bot
_WS_PORT = int(os.getenv("WS_BOT_PORT", "8765"))
_WS_SESSION_ID = uuid.uuid4().hex
_ws_bot_task: asyncio.Task | None = None


def _load_bot(example_folder: str):
    path = os.path.join(os.path.dirname(__file__), "examples", example_folder, "bot.py")
    spec = importlib.util.spec_from_file_location(f"{example_folder}.bot", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _start_ws_bot():
    """Start (or restart) the always-on WebSocket bot as an asyncio task."""
    global _ws_bot_task, _WS_SESSION_ID
    if _ws_bot_task and not _ws_bot_task.done():
        _ws_bot_task.cancel()
    _WS_SESSION_ID = uuid.uuid4().hex
    run_bot = _load_bot("04_websocket_flutter").run_bot
    _ws_bot_task = asyncio.create_task(
        run_bot("0.0.0.0", _WS_PORT, _WS_SESSION_ID)
    )


# ---------------------------------------------------------------------------
# Lifespan
# ---------------------------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    global _daily_helper, _http_session
    _http_session = aiohttp.ClientSession()
    _daily_helper = DailyRESTHelper(
        daily_api_key=os.environ["DAILY_API_KEY"],
        daily_api_url=os.getenv("DAILY_API_URL", "https://api.daily.co/v1"),
        aiohttp_session=_http_session,
    )
    _start_ws_bot()
    yield
    await _http_session.close()
    if _ws_bot_task and not _ws_bot_task.done():
        _ws_bot_task.cancel()


# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------

app = FastAPI(lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Routers
# ---------------------------------------------------------------------------

def _load_router(example_folder: str):
    path = os.path.join(os.path.dirname(__file__), "examples", example_folder, "router.py")
    spec = importlib.util.spec_from_file_location(f"{example_folder}.router", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.router

daily_bot_router = _load_router("01_basic_daily")
calendar_bot_router = _load_router("02_tool_chain")
transcript_bot_router = _load_router("03_observers_ui")
websocket_bot_router = _load_router("04_websocket_flutter")
phone_bot_router = _load_router("05_twilio_phone")
meeting_bot_router = _load_router("06_recall_meeting")
avatar_iframe_router = _load_router("07_avatar_tavus")
avatar_webrtc_router = _load_router("08_avatar_tavus_webrtc")

app.include_router(daily_bot_router)
app.include_router(calendar_bot_router)
app.include_router(transcript_bot_router)
app.include_router(phone_bot_router)
app.include_router(websocket_bot_router)
app.include_router(meeting_bot_router)
app.include_router(avatar_iframe_router)
app.include_router(avatar_webrtc_router)
