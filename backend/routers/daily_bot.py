import os
import subprocess
import sys

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from api.daily import create_room_with_tokens, delete_room

router = APIRouter(prefix="/api/daily-bot")


@router.post("/start")
async def start(state=None):
    from app import _daily_helper, _bot_procs
    room_url, bot_token, user_token = await create_room_with_tokens(_daily_helper)
    bot_script = os.path.join(
        os.path.dirname(__file__), "..", "examples", "01_basic_daily", "bot.py"
    )
    proc = subprocess.Popen(
        [sys.executable, bot_script, "-u", room_url, "-t", bot_token],
        cwd=os.path.join(os.path.dirname(__file__), ".."),
    )
    _bot_procs[room_url] = proc
    return JSONResponse({"room_url": room_url, "token": user_token})


@router.post("/stop")
async def stop(room_url: str):
    from app import _daily_helper, _bot_procs
    proc = _bot_procs.pop(room_url, None)
    if proc:
        proc.terminate()
    await delete_room(_daily_helper, room_url)
    return JSONResponse({"stopped": True})
