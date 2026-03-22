import asyncio
import importlib.util
import os

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from api.tavus import create_conversation, end_conversation

router = APIRouter(prefix="/api/avatar-webrtc")

_bot = importlib.util.spec_from_file_location(
    "08_avatar_tavus_webrtc.bot", os.path.join(os.path.dirname(__file__), "bot.py")
)
_bot_mod = importlib.util.module_from_spec(_bot)
_bot.loader.exec_module(_bot_mod)
run_bot = _bot_mod.run_bot


@router.post("/start")
async def start():
    from app import _bot_procs
    conversation_id, conversation_url = await create_conversation()
    _bot_procs[f"08:{conversation_id}"] = asyncio.create_task(run_bot(conversation_url))
    return JSONResponse({"conversation_id": conversation_id, "conversation_url": conversation_url})


@router.post("/stop")
async def stop(conversation_id: str):
    from app import _bot_procs
    task = _bot_procs.pop(f"08:{conversation_id}", None)
    if task:
        task.cancel()
    await end_conversation(conversation_id)
    return JSONResponse({"stopped": True})
