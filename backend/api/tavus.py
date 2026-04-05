import os

import aiohttp
from fastapi import HTTPException


async def create_conversation() -> tuple[str, str]:
    """Create a Tavus conversation and return (conversation_id, conversation_url)."""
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

    return data["conversation_id"], data["conversation_url"]


async def end_conversation(conversation_id: str) -> None:
    """End a Tavus conversation (best-effort, swallows errors)."""
    tavus_api_key = os.environ.get("TAVUS_API_KEY", "")
    if not tavus_api_key or not conversation_id:
        return
    async with aiohttp.ClientSession() as session:
        try:
            await session.post(
                f"https://tavusapi.com/v2/conversations/{conversation_id}/end",
                headers={"x-api-key": tavus_api_key},
            )
        except Exception:
            pass
