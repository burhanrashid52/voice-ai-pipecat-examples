import os
import subprocess
import sys

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from api.tavus import create_conversation, end_conversation

router = APIRouter(prefix="/api/avatar-webrtc")


@router.post("/start")
async def start():
    from app import _bot_procs
    conversation_id, conversation_url = await create_conversation()
    bot_script = os.path.join(
        os.path.dirname(__file__), "..", "examples", "08_avatar_tavus_webrtc", "bot.py"
    )
    bot_env = {**os.environ, "TAVUS_SAMPLE_ROOM_URL": conversation_url}
    proc = subprocess.Popen(
        [sys.executable, bot_script, "-c", conversation_url],
        cwd=os.path.join(os.path.dirname(__file__), ".."),
        env=bot_env,
    )
    _bot_procs[f"08:{conversation_id}"] = proc
    return JSONResponse({"conversation_id": conversation_id, "conversation_url": conversation_url})


@router.post("/stop")
async def stop(conversation_id: str):
    from app import _bot_procs
    proc = _bot_procs.pop(f"08:{conversation_id}", None)
    if proc:
        proc.terminate()
    await end_conversation(conversation_id)
    return JSONResponse({"stopped": True})
