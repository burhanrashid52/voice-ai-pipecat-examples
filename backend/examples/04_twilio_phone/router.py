"""Router for Example 04 — Twilio Phone Call.

Endpoints:
  POST /api/phone-bot/call        — Make an outbound call to a given phone number.
  POST /api/phone-bot/twiml       — Twilio webhook: returns TwiML that opens a Media Stream.
  WS   /api/phone-bot/ws/{sid}    — Twilio Media Streams WebSocket; runs the Pipecat bot.
  POST /api/phone-bot/stop        — Hang up / cancel the active call.

How it works:
  1. Frontend POSTs to /call with a `to` phone number.
  2. We use the Twilio REST API to place an outbound call.
     The call's `url` parameter points Twilio to our /twiml endpoint.
  3. Twilio fetches /twiml, which returns TwiML instructing Twilio to open a
     Media Streams WebSocket to /ws/{session_id}.
  4. Twilio connects to our WebSocket; we run the Pipecat pipeline.
  5. The caller hears the bot; the transcript appears on the web dashboard.
"""

import importlib.util
import json
import os
import uuid

from fastapi import APIRouter, Request, WebSocket
from fastapi.responses import JSONResponse, Response

from api.twilio import make_call, hangup_call

router = APIRouter(prefix="/api/phone-bot")

# ---------------------------------------------------------------------------
# Active phone sessions: session_id → { call_sid, pipeline_task }
# ---------------------------------------------------------------------------
_phone_sessions: dict[str, dict] = {}

# ---------------------------------------------------------------------------
# Load bot module
# ---------------------------------------------------------------------------
_bot_spec = importlib.util.spec_from_file_location(
    "04_twilio_phone.bot", os.path.join(os.path.dirname(__file__), "bot.py")
)
_bot_mod = importlib.util.module_from_spec(_bot_spec)
_bot_spec.loader.exec_module(_bot_mod)
run_phone_bot = _bot_mod.run_phone_bot


def _public_http_base() -> str:
    """Return the publicly reachable HTTP(S) base URL for TwiML webhooks.

    Reads PUBLIC_BASE_URL first, then falls back to PUBLIC_WS_BASE_URL with
    the WebSocket scheme converted to HTTP(S) so Twilio accepts it.
    """
    url = os.getenv("PUBLIC_BASE_URL") or os.getenv("PUBLIC_WS_BASE_URL", "http://localhost:7860")
    return url.replace("wss://", "https://").replace("ws://", "http://")


def _public_ws_base() -> str:
    """Return the publicly reachable WS(S) base URL for Media Streams."""
    url = os.getenv("PUBLIC_WS_BASE_URL", "ws://localhost:7860")
    return url.replace("https://", "wss://").replace("http://", "ws://")


# ---------------------------------------------------------------------------
# POST /api/phone-bot/call — initiate outbound call
# ---------------------------------------------------------------------------

@router.post("/call")
async def call(to: str):
    """Place an outbound Twilio call to `to` (E.164 format, e.g. +15551234567)."""
    from_number = os.environ.get("TWILIO_PHONE_NUMBER")
    if not (os.environ.get("TWILIO_ACCOUNT_SID") and os.environ.get("TWILIO_AUTH_TOKEN") and from_number):
        return JSONResponse(
            {"error": "TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, and TWILIO_PHONE_NUMBER must be set"},
            status_code=500,
        )

    session_id = uuid.uuid4().hex
    twiml_url = f"{_public_http_base()}/api/phone-bot/twiml?session_id={session_id}"

    try:
        result = await make_call(to, from_number, twiml_url)
    except RuntimeError as e:
        body = e.args[0]
        return JSONResponse(
            {"error": body.get("message", "Twilio error"), "twilio": body},
            status_code=400,
        )

    call_sid = result["sid"]
    _phone_sessions[session_id] = {"call_sid": call_sid, "pipeline_task": None}
    return JSONResponse({"session_id": session_id, "call_sid": call_sid})


# ---------------------------------------------------------------------------
# POST /api/phone-bot/twiml — Twilio fetches this when the call connects
# ---------------------------------------------------------------------------

@router.post("/twiml")
@router.get("/twiml")
async def twiml(request: Request, session_id: str):
    """Return TwiML that opens a Media Streams WebSocket to our /ws endpoint."""
    ws_url = f"{_public_ws_base()}/api/phone-bot/ws/{session_id}"

    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<Response>
  <Connect>
    <Stream url="{ws_url}" />
  </Connect>
</Response>"""
    return Response(content=xml, media_type="application/xml")


# ---------------------------------------------------------------------------
# WS /api/phone-bot/ws/{session_id} — Twilio Media Streams connects here
# ---------------------------------------------------------------------------

@router.websocket("/ws/{session_id}")
async def phone_ws(websocket: WebSocket, session_id: str):
    await websocket.accept()

    session = _phone_sessions.get(session_id)
    if session is None:
        await websocket.close(code=1008, reason="Unknown session_id")
        return

    call_sid = session["call_sid"]

    # The TwilioFrameSerializer needs the stream_sid, which arrives in the
    # first "start" message from Twilio. Read it before handing off to the bot.
    stream_sid = None
    async for raw in websocket.iter_text():
        msg = json.loads(raw)
        if msg.get("event") == "start":
            stream_sid = msg["start"]["streamSid"]
            break
        # Ignore "connected" and other pre-start messages

    if not stream_sid:
        await websocket.close(code=1011, reason="No start event received")
        return

    import asyncio
    task = asyncio.create_task(
        run_phone_bot(websocket, session_id, stream_sid, call_sid)
    )
    session["pipeline_task"] = task

    try:
        await task
    except asyncio.CancelledError:
        pass
    finally:
        _phone_sessions.pop(session_id, None)


# ---------------------------------------------------------------------------
# POST /api/phone-bot/stop — cancel an active call
# ---------------------------------------------------------------------------

@router.post("/stop")
async def stop(session_id: str):
    session = _phone_sessions.pop(session_id, None)
    if session:
        task = session.get("pipeline_task")
        if task and not task.done():
            task.cancel()

        # Also hang up via Twilio REST API
        call_sid = session.get("call_sid")
        if call_sid:
            await hangup_call(call_sid)

    return JSONResponse({"stopped": True})
