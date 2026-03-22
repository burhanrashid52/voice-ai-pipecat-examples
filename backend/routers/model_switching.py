import os
import subprocess
import sys

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from api.daily import create_room_with_tokens, delete_room

router = APIRouter(prefix="/api/model-switching")

SUPPORTED_MODELS = {
    "gpt-4o",
    "gpt-4o-mini",
    "gemini-2.0-flash",
    "gemini-1.5-pro",
    "claude-sonnet-4-6",
    "claude-haiku-4-5-20251001",
}


@router.post("/start")
async def start(model: str = "gpt-4o"):
    from app import _daily_helper, _bot_procs
    if model not in SUPPORTED_MODELS:
        return JSONResponse(
            {"error": f"Unsupported model '{model}'. Choose from: {', '.join(sorted(SUPPORTED_MODELS))}"},
            status_code=400,
        )
    room_url, bot_token, user_token = await create_room_with_tokens(_daily_helper)
    bot_script = os.path.join(
        os.path.dirname(__file__), "..", "examples", "04_model_switching", "bot.py"
    )
    proc = subprocess.Popen(
        [sys.executable, bot_script, "-u", room_url, "-t", bot_token, "-m", model],
        cwd=os.path.join(os.path.dirname(__file__), ".."),
    )
    _bot_procs[room_url] = proc
    return JSONResponse({"room_url": room_url, "token": user_token, "model": model})


@router.post("/stop")
async def stop(room_url: str):
    from app import _daily_helper, _bot_procs
    proc = _bot_procs.pop(room_url, None)
    if proc:
        proc.terminate()
    await delete_room(_daily_helper, room_url)
    return JSONResponse({"stopped": True})
