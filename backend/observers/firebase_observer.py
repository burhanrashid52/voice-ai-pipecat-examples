import json
import os
import time

import firebase_admin
from firebase_admin import credentials, db
from loguru import logger

from pipecat.frames.frames import (
    LLMFullResponseEndFrame,
    LLMFullResponseStartFrame,
    LLMTextFrame,
    TranscriptionFrame,
    UserStoppedSpeakingFrame,
)
from pipecat.observers.base_observer import BaseObserver, FramePushed


def init_firebase():
    """Initialize Firebase Admin SDK (idempotent — safe to call multiple times)."""
    if firebase_admin._apps:
        return
    service_account_json = os.environ.get("FIREBASE_SERVICE_ACCOUNT")
    if not service_account_json:
        raise RuntimeError("FIREBASE_SERVICE_ACCOUNT env var is not set")
    database_url = os.environ.get("VITE_FIREBASE_DATABASE_URL")
    if not database_url:
        raise RuntimeError("VITE_FIREBASE_DATABASE_URL env var is not set")
    cred = credentials.Certificate(json.loads(service_account_json))
    firebase_admin.initialize_app(cred, {"databaseURL": database_url})


def get_session_ref(session_id: str):
    """Return a Firebase DB reference for the given session."""
    return db.reference(f"sessions/{session_id}")


class FirebaseTranscriptObserver(BaseObserver):
    """Captures user utterances, bot replies, and tool call results → Firebase Realtime DB."""

    def __init__(self, session_ref, **kwargs):
        super().__init__(**kwargs)
        self._session_ref = session_ref
        self._bot_text_buffer: list[str] = []
        self._user_text_buffer: list[str] = []

    async def on_push_frame(self, data: FramePushed):
        frame = data.frame

        if isinstance(frame, TranscriptionFrame) and frame.finalized:
            text = frame.text.strip()
            if text:
                self._user_text_buffer.append(text)

        elif isinstance(frame, UserStoppedSpeakingFrame):
            if self._user_text_buffer:
                self._write_message("user", " ".join(self._user_text_buffer))
                self._user_text_buffer = []

        elif isinstance(frame, LLMFullResponseStartFrame):
            self._bot_text_buffer = []

        elif isinstance(frame, LLMTextFrame):
            self._bot_text_buffer.append(frame.text)

        elif isinstance(frame, LLMFullResponseEndFrame):
            full_text = "".join(self._bot_text_buffer).strip()
            if full_text:
                self._write_message("assistant", full_text)
            self._bot_text_buffer = []

    def write_tool_result(self, tool_name: str, result):
        """Called directly by tool functions to push results to Firebase."""
        self._write_message("tool", f"[{tool_name}] {json.dumps(result, ensure_ascii=False)}")

    def _write_message(self, role: str, text: str):
        try:
            self._session_ref.child("messages").push({
                "role": role,
                "text": text,
                "ts": int(time.time() * 1000),
            })
        except Exception as e:
            logger.warning(f"Firebase write failed: {e}")
