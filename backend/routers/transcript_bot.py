import os
import subprocess
import sys
import uuid

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from api.daily import create_room_with_tokens, delete_room

router = APIRouter(prefix="/api/transcript-bot")


@router.post("/start")
async def start():
    from app import _daily_helper, _bot_procs
    room_url, bot_token, user_token = await create_room_with_tokens(_daily_helper)
    session_id = uuid.uuid4().hex
    bot_script = os.path.join(
        os.path.dirname(__file__), "..", "examples", "03_observers_ui", "bot.py"
    )
    proc = subprocess.Popen(
        [sys.executable, bot_script, "-u", room_url, "-t", bot_token, "-s", session_id],
        cwd=os.path.join(os.path.dirname(__file__), ".."),
    )
    _bot_procs[room_url] = proc
    return JSONResponse({"room_url": room_url, "token": user_token, "session_id": session_id})


@router.post("/stop")
async def stop(room_url: str):
    from app import _daily_helper, _bot_procs
    proc = _bot_procs.pop(room_url, None)
    if proc:
        proc.terminate()
    await delete_room(_daily_helper, room_url)
    return JSONResponse({"stopped": True})
