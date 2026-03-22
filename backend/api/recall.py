import os

import aiohttp


def recall_base_url() -> str:
    region = os.getenv("RECALLAI_REGION", "us-west-2")
    return f"https://{region}.recall.ai"


async def send_bot_to_meeting(
    http_session: aiohttp.ClientSession,
    meeting_url: str,
    ws_url: str,
    bot_name: str = "PipecatBot",
) -> dict:
    """Send a Recall.ai bot to a meeting. Returns the full bot object from Recall API."""
    recall_api_key = os.environ["RECALLAI_API_KEY"]

    async with http_session.post(
        f"{recall_base_url()}/api/v1/bot/",
        headers={
            "Authorization": f"Token {recall_api_key}",
            "Content-Type": "application/json",
        },
        json={
            "meeting_url": meeting_url,
            "bot_name": bot_name,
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
            raise RuntimeError(f"Recall API error {resp.status}: {body}")
        return await resp.json()


async def get_bot_status(http_session: aiohttp.ClientSession, recall_bot_id: str) -> dict:
    """Fetch current status of a Recall bot."""
    recall_api_key = os.environ["RECALLAI_API_KEY"]
    async with http_session.get(
        f"{recall_base_url()}/api/v1/bot/{recall_bot_id}/",
        headers={"Authorization": f"Token {recall_api_key}"},
    ) as resp:
        if resp.status != 200:
            body = await resp.text()
            raise RuntimeError(f"Recall API error {resp.status}: {body}")
        return await resp.json()


async def remove_bot(http_session: aiohttp.ClientSession, recall_bot_id: str) -> None:
    """Tell Recall to leave the meeting (best-effort, swallows errors)."""
    recall_api_key = os.environ.get("RECALLAI_API_KEY", "")
    if not recall_api_key:
        return
    try:
        async with http_session.post(
            f"{recall_base_url()}/api/v1/bot/{recall_bot_id}/leave_call/",
            headers={"Authorization": f"Token {recall_api_key}"},
        ):
            pass
    except Exception:
        pass
