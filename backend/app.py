import asyncio
import os
import socket
import subprocess
import sys
import uuid
from contextlib import asynccontextmanager

import aiohttp
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from pipecat.transports.daily.utils import DailyRESTHelper

load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), "../.env"))

# ---------------------------------------------------------------------------
# Shared state
# ---------------------------------------------------------------------------

# room_url / conversation_id -> subprocess.Popen
_bot_procs: dict[str, subprocess.Popen] = {}
_daily_helper: DailyRESTHelper | None = None
_http_session: aiohttp.ClientSession | None = None

# recall_bot_id -> { session_id, stop_event, pipeline_task }
_recall_sessions: dict[str, dict] = {}

# Example 05 — single always-on WebSocket bot
_WS_PORT = int(os.getenv("WS_BOT_PORT", "8765"))
_WS_SESSION_ID = uuid.uuid4().hex
_ws_bot_proc: subprocess.Popen | None = None


def _start_ws_bot():
    """Spawn (or restart) the always-on WebSocket bot subprocess."""
    global _ws_bot_proc, _WS_SESSION_ID
    if _ws_bot_proc and _ws_bot_proc.poll() is None:
        _ws_bot_proc.terminate()
        _ws_bot_proc.wait()
    _WS_SESSION_ID = uuid.uuid4().hex
    bot_script = os.path.join(
        os.path.dirname(__file__), "examples", "05_websocket_flutter", "bot.py"
    )
    _ws_bot_proc = subprocess.Popen(
        [sys.executable, bot_script, "--host", "0.0.0.0", "-p", str(_WS_PORT), "-s", _WS_SESSION_ID],
        cwd=os.path.dirname(__file__),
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
    if _ws_bot_proc:
        _ws_bot_proc.terminate()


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
    import importlib.util
    path = os.path.join(os.path.dirname(__file__), "examples", example_folder, "router.py")
    spec = importlib.util.spec_from_file_location(f"{example_folder}.router", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.router

daily_bot_router = _load_router("01_basic_daily")
calendar_bot_router = _load_router("02_tool_chain")
transcript_bot_router = _load_router("03_observers_ui")
model_switching_router = _load_router("04_model_switching")
websocket_bot_router = _load_router("05_websocket_flutter")
meeting_bot_router = _load_router("06_recall_meeting")
avatar_iframe_router = _load_router("07_avatar_tavus")
avatar_webrtc_router = _load_router("08_avatar_tavus_webrtc")

app.include_router(daily_bot_router)
app.include_router(calendar_bot_router)
app.include_router(transcript_bot_router)
app.include_router(model_switching_router)
app.include_router(websocket_bot_router)
app.include_router(meeting_bot_router)
app.include_router(avatar_iframe_router)
app.include_router(avatar_webrtc_router)
