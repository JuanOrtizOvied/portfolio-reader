"""Chat endpoints.

POST /api/v1/chat            — send a message (text + optional file attachments)
GET  /api/v1/chat/{session_id}/history — retrieve conversation history
"""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, File, Form, HTTPException, UploadFile, status
from fastapi.responses import JSONResponse

from src.api.schemas.conversation import ChatResponse, HistoryResponse
from src.core.config import get_settings

router = APIRouter(tags=["chat"])

# ---------------------------------------------------------------------------
# In-memory session store
# Replaced by PostgreSQL persistence in a later phase.
# ---------------------------------------------------------------------------
_sessions: dict[str, dict[str, Any]] = {}


def _get_or_create_session(session_id: str | None) -> str:
    """Return an existing session ID or create a new one."""
    if session_id and session_id in _sessions:
        return session_id

    new_id = session_id or str(uuid.uuid4())
    _sessions[new_id] = {
        "messages": [],
        "portfolio_funds": [],
        "portfolio_confirmed": False,
        "fund_analyses": [],
        "investigation_progress": {},
        "uploaded_documents": [],
        "web_search_cache": {},
    }
    return new_id


def _validate_upload(file: UploadFile) -> None:
    """Raise HTTPException if the file type or size is not allowed."""
    settings = get_settings()
    if file.content_type not in settings.allowed_file_types:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=(
                f"File type '{file.content_type}' is not supported. "
                f"Allowed types: {settings.allowed_file_types}"
            ),
        )


# ---------------------------------------------------------------------------
# POST /api/v1/chat
# ---------------------------------------------------------------------------


@router.post("/chat", response_model=ChatResponse, status_code=status.HTTP_200_OK)
async def chat(
    session_id: str | None = Form(None),
    message: str | None = Form(None),
    files: list[UploadFile] = File(default=[]),
) -> ChatResponse:
    """
    Send a message to the portfolio advisor agent.

    Accepts multipart/form-data with:
    - session_id (optional): existing session; creates a new one if absent
    - message (optional): text from the investor
    - files (optional): PNG, JPG, WEBP, or PDF attachments

    At least one of `message` or `files` must be provided.
    """
    if not message and not files:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="At least one of 'message' or 'files' must be provided.",
        )

    # Validate file types
    for file in files:
        _validate_upload(file)

    sid = _get_or_create_session(session_id)
    session = _sessions[sid]

    # Record user message
    if message:
        session["messages"].append({"role": "user", "content": message})

    # TODO (Phase 2+): route message through LangGraph graph
    # For now return a placeholder acknowledgement
    file_info = ""
    if files:
        names = [f.filename for f in files]
        file_info = f" I also received {len(files)} file(s): {', '.join(names)}."

    agent_reply = (
        f"Hello! I received your message.{file_info} "
        "I will help you analyze your portfolio. "
        "Please tell me about your mutual fund investments."
    )

    session["messages"].append({"role": "assistant", "content": agent_reply})

    return ChatResponse(
        session_id=sid,
        message=agent_reply,
        portfolio_funds=session["portfolio_funds"],
        portfolio_confirmed=session["portfolio_confirmed"],
        investigation_complete=False,
    )


# ---------------------------------------------------------------------------
# GET /api/v1/chat/{session_id}/history
# ---------------------------------------------------------------------------


@router.get(
    "/chat/{session_id}/history",
    response_model=HistoryResponse,
    status_code=status.HTTP_200_OK,
)
async def get_history(session_id: str) -> HistoryResponse:
    """Return the full conversation history for a session."""
    if session_id not in _sessions:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Session '{session_id}' not found.",
        )

    session = _sessions[session_id]
    return HistoryResponse(
        session_id=session_id,
        messages=session["messages"],
    )
