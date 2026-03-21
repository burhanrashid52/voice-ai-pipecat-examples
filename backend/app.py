import os
import subprocess
import sys
import time
import uuid
from contextlib import asynccontextmanager

import aiohttp
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from pipecat.transports.daily.utils import (
    DailyRESTHelper,
    DailyRoomParams,
    DailyRoomProperties,
)

load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), "../.env"))

# In-memory store: room_url -> subprocess.Popen
_bot_procs: dict[str, subprocess.Popen] = {}
_daily_helper: DailyRESTHelper | None = None
_http_session: aiohttp.ClientSession | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _daily_helper, _http_session
    _http_session = aiohttp.ClientSession()
    _daily_helper = DailyRESTHelper(
        daily_api_key=os.environ["DAILY_API_KEY"],
        daily_api_url=os.getenv("DAILY_API_URL", "https://api.daily.co/v1"),
        aiohttp_session=_http_session,
    )
    yield
    await _http_session.close()


app = FastAPI(lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.post("/api/01/start")
async def start_bot():
    """Create a Daily room, spawn the bot subprocess, return room_url + user token."""
    expiry = int(time.time()) + 600  # 10 minutes

    room = await _daily_helper.create_room(
        DailyRoomParams(
            properties=DailyRoomProperties(exp=expiry, enable_chat=False)
        )
    )

    bot_token = await _daily_helper.get_token(room.url, expiry_time=600, owner=True)
    user_token = await _daily_helper.get_token(room.url, expiry_time=600, owner=False)

    bot_script = os.path.join(
        os.path.dirname(__file__), "examples", "01_basic_daily", "bot.py"
    )

    proc = subprocess.Popen(
        [sys.executable, bot_script, "-u", room.url, "-t", bot_token],
        cwd=os.path.dirname(__file__),
    )
    _bot_procs[room.url] = proc

    return JSONResponse({"room_url": room.url, "token": user_token})


@app.post("/api/01/stop")
async def stop_bot(room_url: str):
    """Terminate the bot subprocess and delete the Daily room."""
    proc = _bot_procs.pop(room_url, None)
    if proc:
        proc.terminate()

    try:
        await _daily_helper.delete_room_by_url(room_url)
    except Exception:
        pass

    return JSONResponse({"stopped": True})


# ---------------------------------------------------------------------------
# Example 02 — Tool Chain (Google Calendar)
# ---------------------------------------------------------------------------


@app.post("/api/02/start")
async def start_bot_02():
    """Create a Daily room, spawn the calendar bot subprocess, return room_url + user token."""
    expiry = int(time.time()) + 600  # 10 minutes

    room = await _daily_helper.create_room(
        DailyRoomParams(
            properties=DailyRoomProperties(exp=expiry, enable_chat=False)
        )
    )

    bot_token = await _daily_helper.get_token(room.url, expiry_time=600, owner=True)
    user_token = await _daily_helper.get_token(room.url, expiry_time=600, owner=False)

    bot_script = os.path.join(
        os.path.dirname(__file__), "examples", "02_tool_chain", "bot.py"
    )

    proc = subprocess.Popen(
        [sys.executable, bot_script, "-u", room.url, "-t", bot_token],
        cwd=os.path.dirname(__file__),
    )
    _bot_procs[room.url] = proc

    return JSONResponse({"room_url": room.url, "token": user_token})


@app.post("/api/02/stop")
async def stop_bot_02(room_url: str):
    """Terminate the calendar bot subprocess and delete the Daily room."""
    proc = _bot_procs.pop(room_url, None)
    if proc:
        proc.terminate()

    try:
        await _daily_helper.delete_room_by_url(room_url)
    except Exception:
        pass

    return JSONResponse({"stopped": True})


# ---------------------------------------------------------------------------
# Example 03 — Observers + Firebase Realtime
# ---------------------------------------------------------------------------


@app.post("/api/03/start")
async def start_bot_03():
    """Create a Daily room, spawn the observer bot subprocess, return room_url + tokens."""
    expiry = int(time.time()) + 600  # 10 minutes

    room = await _daily_helper.create_room(
        DailyRoomParams(
            properties=DailyRoomProperties(exp=expiry, enable_chat=False)
        )
    )

    bot_token = await _daily_helper.get_token(room.url, expiry_time=600, owner=True)
    user_token = await _daily_helper.get_token(room.url, expiry_time=600, owner=False)

    session_id = uuid.uuid4().hex

    bot_script = os.path.join(
        os.path.dirname(__file__), "examples", "03_observers_ui", "bot.py"
    )

    proc = subprocess.Popen(
        [sys.executable, bot_script, "-u", room.url, "-t", bot_token, "-s", session_id],
        cwd=os.path.dirname(__file__),
    )
    _bot_procs[room.url] = proc

    return JSONResponse({"room_url": room.url, "token": user_token, "session_id": session_id})


@app.post("/api/03/stop")
async def stop_bot_03(room_url: str):
    """Terminate the observer bot subprocess and delete the Daily room."""
    proc = _bot_procs.pop(room_url, None)
    if proc:
        proc.terminate()

    try:
        await _daily_helper.delete_room_by_url(room_url)
    except Exception:
        pass

    return JSONResponse({"stopped": True})


# ---------------------------------------------------------------------------
# Example 04 — Model Switching
# ---------------------------------------------------------------------------

SUPPORTED_MODELS = {
    "gpt-4o",
    "gpt-4o-mini",
    "gemini-2.0-flash",
    "gemini-1.5-pro",
    "claude-sonnet-4-6",
    "claude-haiku-4-5-20251001",
}


@app.post("/api/04/start")
async def start_bot_04(model: str = "gpt-4o"):
    """Create a Daily room, spawn the model-switching bot subprocess, return room_url + user token."""
    if model not in SUPPORTED_MODELS:
        return JSONResponse(
            {"error": f"Unsupported model '{model}'. Choose from: {', '.join(sorted(SUPPORTED_MODELS))}"},
            status_code=400,
        )

    expiry = int(time.time()) + 600  # 10 minutes

    room = await _daily_helper.create_room(
        DailyRoomParams(
            properties=DailyRoomProperties(exp=expiry, enable_chat=False)
        )
    )

    bot_token = await _daily_helper.get_token(room.url, expiry_time=600, owner=True)
    user_token = await _daily_helper.get_token(room.url, expiry_time=600, owner=False)

    bot_script = os.path.join(
        os.path.dirname(__file__), "examples", "04_model_switching", "bot.py"
    )

    proc = subprocess.Popen(
        [sys.executable, bot_script, "-u", room.url, "-t", bot_token, "-m", model],
        cwd=os.path.dirname(__file__),
    )
    _bot_procs[room.url] = proc

    return JSONResponse({"room_url": room.url, "token": user_token, "model": model})


@app.post("/api/04/stop")
async def stop_bot_04(room_url: str):
    """Terminate the model-switching bot subprocess and delete the Daily room."""
    proc = _bot_procs.pop(room_url, None)
    if proc:
        proc.terminate()

    try:
        await _daily_helper.delete_room_by_url(room_url)
    except Exception:
        pass

    return JSONResponse({"stopped": True})
