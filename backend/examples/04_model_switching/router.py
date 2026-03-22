import asyncio
import importlib.util
import os

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from api.daily import create_room_with_tokens, delete_room

router = APIRouter(prefix="/api/model-switching")

_bot = importlib.util.spec_from_file_location(
    "04_model_switching.bot", os.path.join(os.path.dirname(__file__), "bot.py")
)
_bot_mod = importlib.util.module_from_spec(_bot)
_bot.loader.exec_module(_bot_mod)
run_bot = _bot_mod.run_bot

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
    _bot_procs[room_url] = asyncio.create_task(run_bot(room_url, bot_token, model))
    return JSONResponse({"room_url": room_url, "token": user_token, "model": model})


@router.post("/stop")
async def stop(room_url: str):
    from app import _daily_helper, _bot_procs
    task = _bot_procs.pop(room_url, None)
    if task:
        task.cancel()
    await delete_room(_daily_helper, room_url)
    return JSONResponse({"stopped": True})
