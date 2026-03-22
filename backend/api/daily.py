import os
import time

from pipecat.transports.daily.utils import (
    DailyRESTHelper,
    DailyRoomParams,
    DailyRoomProperties,
)


async def create_room_with_tokens(
    daily_helper: DailyRESTHelper,
    expiry_seconds: int = 600,
) -> tuple[str, str, str]:
    """Create a Daily room and return (room_url, bot_token, user_token)."""
    expiry = int(time.time()) + expiry_seconds
    room = await daily_helper.create_room(
        DailyRoomParams(
            properties=DailyRoomProperties(exp=expiry, enable_chat=False)
        )
    )
    bot_token = await daily_helper.get_token(room.url, expiry_time=expiry_seconds, owner=True)
    user_token = await daily_helper.get_token(room.url, expiry_time=expiry_seconds, owner=False)
    return room.url, bot_token, user_token


async def delete_room(daily_helper: DailyRESTHelper, room_url: str) -> None:
    """Delete a Daily room (best-effort, swallows errors)."""
    try:
        await daily_helper.delete_room_by_url(room_url)
    except Exception:
        pass
