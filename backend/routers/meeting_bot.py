import asyncio
import importlib.util
import os
import uuid

from fastapi import APIRouter, WebSocket
from fastapi.responses import JSONResponse

from api.recall import send_bot_to_meeting, get_bot_status, remove_bot

router = APIRouter(prefix="/api/meeting-bot")


def _our_ws_base() -> str:
    return os.getenv("PUBLIC_WS_BASE_URL", "ws://localhost:7860")


@router.post("/start")
async def start(meeting_url: str, recall_bot_name: str = "PipecatBot"):
    from app import _http_session, _recall_sessions
    recall_api_key = os.environ.get("RECALLAI_API_KEY")
    if not recall_api_key:
        return JSONResponse({"error": "RECALLAI_API_KEY is not set"}, status_code=500)

    session_id = uuid.uuid4().hex
    ws_url = f"{_our_ws_base()}/api/meeting-bot/ws/{session_id}"
    print(f"[meeting-bot] Recall WebSocket URL: {ws_url}", flush=True)

    try:
        recall_bot = await send_bot_to_meeting(_http_session, meeting_url, ws_url, recall_bot_name)
    except RuntimeError as e:
        return JSONResponse({"error": str(e)}, status_code=502)

    recall_bot_id = recall_bot["id"]
    _recall_sessions[recall_bot_id] = {
        "session_id": session_id,
        "stop_event": asyncio.Event(),
        "pipeline_task": None,
    }

    return JSONResponse({"recall_bot_id": recall_bot_id, "session_id": session_id})


@router.get("/status/{recall_bot_id}")
async def status(recall_bot_id: str):
    from app import _http_session, _recall_sessions
    try:
        bot_data = await get_bot_status(_http_session, recall_bot_id)
    except RuntimeError as e:
        return JSONResponse({"error": str(e)}, status_code=502)

    status_changes = bot_data.get("status_changes") or []
    current_status = status_changes[-1].get("code", "unknown") if status_changes else "unknown"
    session = _recall_sessions.get(recall_bot_id, {})

    return JSONResponse({
        "status": current_status,
        "session_id": session.get("session_id"),
        "in_call": current_status in ("in_call_not_recording", "in_call_recording", "recording"),
    })


@router.post("/stop")
async def stop(recall_bot_id: str):
    from app import _http_session, _recall_sessions
    session = _recall_sessions.pop(recall_bot_id, None)
    if session:
        session["stop_event"].set()
    await remove_bot(_http_session, recall_bot_id)
    return JSONResponse({"stopped": True})


@router.websocket("/ws/{session_id}")
async def recall_audio_ws(websocket: WebSocket, session_id: str):
    await websocket.accept()
    from app import _recall_sessions
    session = next(
        (s for s in _recall_sessions.values() if s["session_id"] == session_id),
        None,
    )
    if session is None:
        await websocket.close(code=1008, reason="Unknown session_id")
        return

    bot_module_path = os.path.join(
        os.path.dirname(__file__), "..", "examples", "06_recall_meeting", "bot.py"
    )
    spec = importlib.util.spec_from_file_location("recall_bot_06", bot_module_path)
    recall_bot_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(recall_bot_mod)
    await recall_bot_mod.run_recall_bot(websocket, session_id)
