import os

import aiohttp


def _account_sid() -> str:
    return os.environ["TWILIO_ACCOUNT_SID"]


def _auth_token() -> str:
    return os.environ["TWILIO_AUTH_TOKEN"]


def _calls_url() -> str:
    return f"https://api.twilio.com/2010-04-01/Accounts/{_account_sid()}/Calls.json"


def _call_url(call_sid: str) -> str:
    return f"https://api.twilio.com/2010-04-01/Accounts/{_account_sid()}/Calls/{call_sid}.json"


async def make_call(to: str, from_number: str, twiml_url: str) -> dict:
    """Place an outbound Twilio call. Returns the Twilio call object (includes `sid`)."""
    async with aiohttp.ClientSession() as http:
        async with http.post(
            _calls_url(),
            data={"To": to, "From": from_number, "Url": twiml_url},
            auth=aiohttp.BasicAuth(_account_sid(), _auth_token()),
        ) as resp:
            body = await resp.json()
            if resp.status not in (200, 201):
                raise RuntimeError(body)
            return body


async def hangup_call(call_sid: str) -> None:
    """Hang up an active Twilio call (best-effort, swallows errors)."""
    try:
        async with aiohttp.ClientSession() as http:
            async with http.post(
                _call_url(call_sid),
                data={"Status": "completed"},
                auth=aiohttp.BasicAuth(_account_sid(), _auth_token()),
            ):
                pass
    except Exception:
        pass
