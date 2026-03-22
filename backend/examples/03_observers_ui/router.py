import asyncio
import importlib.util
import os
import uuid

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from api.daily import create_room_with_tokens, delete_room

router = APIRouter(prefix="/api/transcript-bot")

_bot = importlib.util.spec_from_file_location(
    "03_observers_ui.bot", os.path.join(os.path.dirname(__file__), "bot.py")
)
_bot_mod = importlib.util.module_from_spec(_bot)
_bot.loader.exec_module(_bot_mod)
run_bot = _bot_mod.run_bot


@router.post("/start")
async def start():
    from app import _daily_helper, _bot_procs
    room_url, bot_token, user_token = await create_room_with_tokens(_daily_helper)
    session_id = uuid.uuid4().hex
    _bot_procs[room_url] = asyncio.create_task(run_bot(room_url, bot_token, session_id))
    return JSONResponse({"room_url": room_url, "token": user_token, "session_id": session_id})


@router.post("/stop")
async def stop(room_url: str):
    from app import _daily_helper, _bot_procs
    task = _bot_procs.pop(room_url, None)
    if task:
        task.cancel()
    await delete_room(_daily_helper, room_url)
    return JSONResponse({"stopped": True})
