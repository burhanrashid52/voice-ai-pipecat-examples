import socket
import os

from fastapi import APIRouter
from fastapi.responses import JSONResponse

router = APIRouter(prefix="/api/websocket-bot")


def _lan_ip() -> str:
    if host := os.getenv("WS_BOT_HOST"):
        return host
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"


@router.get("/info")
async def info():
    from app import _WS_PORT, _WS_SESSION_ID
    return JSONResponse({
        "ws_url": f"ws://{_lan_ip()}:{_WS_PORT}",
        "session_id": _WS_SESSION_ID,
    })


@router.post("/reset")
async def reset():
    from app import _WS_PORT, _start_ws_bot, _WS_SESSION_ID
    _start_ws_bot()
    from app import _WS_SESSION_ID
    return JSONResponse({
        "ws_url": f"ws://{_lan_ip()}:{_WS_PORT}",
        "session_id": _WS_SESSION_ID,
    })
