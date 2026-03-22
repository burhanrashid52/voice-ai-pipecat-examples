import asyncio
import os
import socket
import subprocess
import sys
import time
import uuid
from contextlib import asynccontextmanager

import aiohttp
from dotenv import load_dotenv
from fastapi import FastAPI, WebSocket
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

# Example 05 — single always-on WebSocket bot
_WS_PORT = int(os.getenv("WS_BOT_PORT", "8765"))
_WS_SESSION_ID = uuid.uuid4().hex  # updated on each reset
_ws_bot_proc: subprocess.Popen | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _daily_helper, _http_session
    _http_session = aiohttp.ClientSession()
    _daily_helper = DailyRESTHelper(
        daily_api_key=os.environ["DAILY_API_KEY"],
        daily_api_url=os.getenv("DAILY_API_URL", "https://api.daily.co/v1"),
        aiohttp_session=_http_session,
    )

    # Start the always-on WebSocket bot for Example 05
    _start_ws_bot()

    yield

    await _http_session.close()
    if _ws_bot_proc:
        _ws_bot_proc.terminate()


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


# ---------------------------------------------------------------------------
# Example 07 — Human Avatar with Tavus CVI
# ---------------------------------------------------------------------------


@app.post("/api/07/start")
async def start_bot_07():
    """Create a Tavus conversation and spawn the bot subprocess.

    No Daily room needed — TavusTransport handles the room internally.
    The conversation_url returned to the frontend is opened directly by the user.
    """
    tavus_api_key = os.environ["TAVUS_API_KEY"]
    replica_id = os.environ["TAVUS_REPLICA_ID"]
    persona_id = os.environ.get("TAVUS_PERSONA_ID", "pipecat-stream")

    async with aiohttp.ClientSession() as session:
        async with session.post(
            "https://tavusapi.com/v2/conversations",
            headers={"x-api-key": tavus_api_key, "Content-Type": "application/json"},
            json={"replica_id": replica_id, "persona_id": persona_id},
        ) as resp:
            if not resp.ok:
                body = await resp.text()
                raise HTTPException(status_code=resp.status, detail=f"Tavus error: {body}")
            data = await resp.json()

    conversation_id = data["conversation_id"]
    conversation_url = data["conversation_url"]

    bot_script = os.path.join(
        os.path.dirname(__file__), "examples", "07_avatar_tavus", "bot.py"
    )

    # Pass the already-created conversation URL to the bot via TAVUS_SAMPLE_ROOM_URL.
    # TavusTransport checks this env var and skips creating a second conversation,
    # so only one Tavus conversation is created total.
    bot_env = {**os.environ, "TAVUS_SAMPLE_ROOM_URL": conversation_url}

    proc = subprocess.Popen(
        [sys.executable, bot_script, "-c", conversation_url],
        cwd=os.path.dirname(__file__),
        env=bot_env,
    )
    _bot_procs[conversation_id] = proc

    return JSONResponse({"conversation_id": conversation_id, "conversation_url": conversation_url})


@app.post("/api/07/stop")
async def stop_bot_07(conversation_id: str):
    """Terminate the Tavus avatar bot and end the Tavus conversation."""
    proc = _bot_procs.pop(conversation_id, None)
    if proc:
        proc.terminate()

    tavus_api_key = os.environ.get("TAVUS_API_KEY", "")
    if tavus_api_key and conversation_id:
        async with aiohttp.ClientSession() as session:
            try:
                await session.post(
                    f"https://tavusapi.com/v2/conversations/{conversation_id}/end",
                    headers={"x-api-key": tavus_api_key},
                )
            except Exception:
                pass

    return JSONResponse({"stopped": True})


# ---------------------------------------------------------------------------
# Example 08 — Human Avatar with Tavus CVI — Custom WebRTC (daily-js)
# ---------------------------------------------------------------------------


@app.post("/api/08/start")
async def start_bot_08():
    """Create a Tavus conversation for the custom WebRTC demo (Example 08).

    Same pipeline as Example 07 — creates a Tavus conversation and spawns
    the same bot.py. The difference is on the frontend: instead of embedding
    the conversation_url in an iframe, the web app uses @daily-co/daily-js
    to join the underlying Daily.co room programmatically, giving full
    control over the video UI (custom <video> element, no Tavus chrome).
    """
    tavus_api_key = os.environ["TAVUS_API_KEY"]
    replica_id = os.environ["TAVUS_REPLICA_ID"]
    persona_id = os.environ.get("TAVUS_PERSONA_ID", "pipecat-stream")

    async with aiohttp.ClientSession() as session:
        async with session.post(
            "https://tavusapi.com/v2/conversations",
            headers={"x-api-key": tavus_api_key, "Content-Type": "application/json"},
            json={"replica_id": replica_id, "persona_id": persona_id},
        ) as resp:
            if not resp.ok:
                body = await resp.text()
                raise HTTPException(status_code=resp.status, detail=f"Tavus error: {body}")
            data = await resp.json()

    conversation_id = data["conversation_id"]
    conversation_url = data["conversation_url"]

    bot_script = os.path.join(
        os.path.dirname(__file__), "examples", "08_avatar_tavus_webrtc", "bot.py"
    )
    bot_env = {**os.environ, "TAVUS_SAMPLE_ROOM_URL": conversation_url}
    proc = subprocess.Popen(
        [sys.executable, bot_script, "-c", conversation_url],
        cwd=os.path.dirname(__file__),
        env=bot_env,
    )
    _bot_procs[f"08:{conversation_id}"] = proc

    return JSONResponse({"conversation_id": conversation_id, "conversation_url": conversation_url})


@app.post("/api/08/stop")
async def stop_bot_08(conversation_id: str):
    """Terminate the custom WebRTC Tavus bot and end the conversation."""
    proc = _bot_procs.pop(f"08:{conversation_id}", None)
    if proc:
        proc.terminate()

    tavus_api_key = os.environ.get("TAVUS_API_KEY", "")
    if tavus_api_key and conversation_id:
        async with aiohttp.ClientSession() as session:
            try:
                await session.post(
                    f"https://tavusapi.com/v2/conversations/{conversation_id}/end",
                    headers={"x-api-key": tavus_api_key},
                )
            except Exception:
                pass

    return JSONResponse({"stopped": True})


# ---------------------------------------------------------------------------
# Example 06 — Recall.ai Meeting Bot
#
# How Recall.ai audio I/O works (per docs.recall.ai):
#
#   INPUT  (meeting audio → us):
#     Recall PUSHES audio to a WebSocket URL we provide at bot-creation time.
#     We run a WebSocket *server* endpoint here: GET /api/06/ws/{session_id}
#     Recall sends JSON messages: { "event": "audio_mixed_raw.data",
#                                   "data": { "data": { "buffer": "<base64 PCM>" } } }
#     Audio format: mono 16-bit signed LE PCM at 16 kHz.
#
#   OUTPUT (us → meeting):
#     We POST base64-encoded MP3 to:
#     POST https://{region}.recall.ai/api/v1/bot/{id}/output_audio/
#     Body: { "kind": "mp3", "b64_data": "<base64 mp3>" }
#
# Environment variables:
#   RECALLAI_API_KEY   — API key from app.recall.ai (header: Authorization: Token <key>)
#   RECALLAI_REGION    — e.g. "us-west-2" (default). Other options: eu-west-2, ap-southeast-1
#   PUBLIC_WS_BASE_URL — publicly reachable base URL for our WebSocket endpoint,
#                        e.g. "wss://abc123.ngrok.io" (Recall must be able to reach this)
# ---------------------------------------------------------------------------

# recall_bot_id -> { session_id, stop_event, task }
_recall_sessions: dict[str, dict] = {}


def _recall_base_url() -> str:
    region = os.getenv("RECALLAI_REGION", "us-west-2")
    return f"https://{region}.recall.ai"


def _our_ws_base() -> str:
    """Publicly reachable WebSocket base URL for our /api/06/ws/{session_id} endpoint.
    Set PUBLIC_WS_BASE_URL in .env, e.g. wss://abc123.ngrok.io"""
    return os.getenv("PUBLIC_WS_BASE_URL", "ws://localhost:7860")


@app.post("/api/06/start")
async def start_bot_06(meeting_url: str, recall_bot_name: str = "PipecatBot"):
    """Create a Recall.ai bot and send it to the meeting.

    Recall will push meeting audio to our WebSocket endpoint
    (/api/06/ws/{session_id}) once the bot joins the call.
    """
    recall_api_key = os.environ.get("RECALLAI_API_KEY")
    if not recall_api_key:
        return JSONResponse({"error": "RECALLAI_API_KEY is not set"}, status_code=500)

    session_id = uuid.uuid4().hex
    ws_url = f"{_our_ws_base()}/api/06/ws/{session_id}"
    print(f"[06] Recall WebSocket URL: {ws_url}", flush=True)

    async with _http_session.post(
        f"{_recall_base_url()}/api/v1/bot/",
        headers={
            "Authorization": f"Token {recall_api_key}",
            "Content-Type": "application/json",
        },
        json={
            "meeting_url": meeting_url,
            "bot_name": recall_bot_name,
            "recording_config": {
                "audio_mixed_raw": {},
                "realtime_endpoints": [
                    {
                        "type": "websocket",
                        "url": ws_url,
                        "events": ["audio_mixed_raw.data"],
                        "headers": {"ngrok-skip-browser-warning": "true"},
                    }
                ],
            },
        },
    ) as resp:
        if resp.status not in (200, 201):
            body = await resp.text()
            return JSONResponse(
                {"error": f"Recall API error {resp.status}: {body}"},
                status_code=502,
            )
        recall_bot = await resp.json()

    recall_bot_id = recall_bot["id"]
    _recall_sessions[recall_bot_id] = {
        "session_id": session_id,
        "stop_event": asyncio.Event(),
        "pipeline_task": None,
    }

    return JSONResponse({
        "recall_bot_id": recall_bot_id,
        "session_id": session_id,
    })


@app.get("/api/06/status/{recall_bot_id}")
async def status_bot_06(recall_bot_id: str):
    """Poll Recall for the bot's current status (web app calls this every 3s)."""
    recall_api_key = os.environ.get("RECALLAI_API_KEY")
    async with _http_session.get(
        f"{_recall_base_url()}/api/v1/bot/{recall_bot_id}/",
        headers={"Authorization": f"Token {recall_api_key}"},
    ) as resp:
        if resp.status != 200:
            body = await resp.text()
            return JSONResponse({"error": f"Recall API error {resp.status}: {body}"}, status_code=502)
        bot_data = await resp.json()

    status_changes = bot_data.get("status_changes") or []
    current_status = status_changes[-1].get("code", "unknown") if status_changes else "unknown"
    session = _recall_sessions.get(recall_bot_id, {})

    return JSONResponse({
        "status": current_status,
        "session_id": session.get("session_id"),
        "in_call": current_status in ("in_call_not_recording", "in_call_recording", "recording"),
    })


@app.post("/api/06/stop")
async def stop_bot_06(recall_bot_id: str):
    """Remove the Recall bot from the meeting and clean up the Pipecat pipeline."""
    recall_api_key = os.environ.get("RECALLAI_API_KEY")

    session = _recall_sessions.pop(recall_bot_id, None)
    if session:
        session["stop_event"].set()

    # Tell Recall to leave the meeting (best-effort)
    if recall_api_key:
        try:
            async with _http_session.post(
                f"{_recall_base_url()}/api/v1/bot/{recall_bot_id}/leave_call/",
                headers={"Authorization": f"Token {recall_api_key}"},
            ) as resp:
                pass
        except Exception:
            pass

    return JSONResponse({"stopped": True})


@app.websocket("/api/06/ws/{session_id}")
async def recall_audio_ws(websocket: WebSocket, session_id: str):
    """WebSocket endpoint that Recall.ai connects to in order to push meeting audio.

    Recall sends JSON messages with base64-encoded PCM audio (16kHz mono 16-bit LE).
    RecallFrameSerializer (in bot.py) decodes those events into InputAudioRawFrame objects.
    TTS audio frames are serialized back as JSON on this same WebSocket — any client
    listening can play them. If nobody is listening, they are silently dropped.
    """
    await websocket.accept()

    # Verify the session exists
    session = next(
        (s for s in _recall_sessions.values() if s["session_id"] == session_id),
        None,
    )
    if session is None:
        await websocket.close(code=1008, reason="Unknown session_id")
        return

    import importlib.util
    bot_module_path = os.path.join(
        os.path.dirname(__file__), "examples", "06_recall_meeting", "bot.py"
    )
    spec = importlib.util.spec_from_file_location("recall_bot_06", bot_module_path)
    recall_bot_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(recall_bot_mod)

    # FastAPIWebsocketTransport owns the WebSocket lifecycle from here
    await recall_bot_mod.run_recall_bot(websocket, session_id)


# ---------------------------------------------------------------------------
# Example 05 — WebSocket Transport (always-on, started at server startup)
# ---------------------------------------------------------------------------


def _start_ws_bot():
    """Spawn (or restart) the always-on WebSocket bot subprocess."""
    global _ws_bot_proc, _WS_SESSION_ID
    if _ws_bot_proc and _ws_bot_proc.poll() is None:
        _ws_bot_proc.terminate()
        _ws_bot_proc.wait()
    _WS_SESSION_ID = uuid.uuid4().hex
    bot_script = os.path.join(
        os.path.dirname(__file__), "examples", "05_websocket_flutter", "bot.py"
    )
    _ws_bot_proc = subprocess.Popen(
        [sys.executable, bot_script, "--host", "0.0.0.0", "-p", str(_WS_PORT), "-s", _WS_SESSION_ID],
        cwd=os.path.dirname(__file__),
    )


def _lan_ip() -> str:
    """Return the machine's LAN IP (same as `ipconfig getifaddr en0`).
    Falls back to WS_BOT_HOST env var, then 127.0.0.1."""
    if host := os.getenv("WS_BOT_HOST"):
        return host
    try:
        # Opens a UDP socket to a public address — no data is sent,
        # but the OS picks the outbound interface IP we want.
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"


@app.get("/api/05/info")
async def info_bot_05():
    """Return the WebSocket URL and session ID for the always-on bot."""
    return JSONResponse({
        "ws_url": f"ws://{_lan_ip()}:{_WS_PORT}",
        "session_id": _WS_SESSION_ID,
    })


@app.post("/api/05/reset")
async def reset_bot_05():
    """Kill the current bot, generate a new session ID, and restart."""
    _start_ws_bot()
    return JSONResponse({
        "ws_url": f"ws://{_lan_ip()}:{_WS_PORT}",
        "session_id": _WS_SESSION_ID,
    })
