"""Chat endpoints.

POST /api/v1/chat            — send a message (text + optional file attachments)
GET  /api/v1/chat/{session_id}/history — retrieve conversation history
"""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, File, Form, HTTPException, UploadFile, status
from langchain_core.messages import HumanMessage

from src.agents.graph import portfolio_graph
from src.agents.state import ConversationState
from src.api.schemas.conversation import ChatResponse, HistoryResponse
from src.core.config import get_settings

router = APIRouter(
    tags=["chat"],
    responses={
        404: {"description": "Session not found"},
        422: {"description": "Validation error — missing message/files or bad format"},
        415: {"description": "Unsupported file type"},
    },
)

# ---------------------------------------------------------------------------
# In-memory session store
# Replaced by PostgreSQL persistence in a later phase.
# ---------------------------------------------------------------------------
_sessions: dict[str, ConversationState] = {}


def _get_or_create_session(session_id: str | None) -> tuple[str, ConversationState]:
    """Return an existing session or create a new one."""
    if session_id and session_id in _sessions:
        return session_id, _sessions[session_id]

    new_id = session_id or str(uuid.uuid4())
    new_state: ConversationState = {
        "messages": [],
        "uploaded_documents": [],
        "portfolio_funds": [],
        "portfolio_confirmed": False,
        "fund_analyses": [],
        "investigation_progress": {},
        "intent": "general_chat",
        "session_id": new_id,
        "web_search_cache": {},
    }
    _sessions[new_id] = new_state
    return new_id, new_state


def _validate_upload(file: UploadFile) -> None:
    """Raise HTTPException if the file type is not allowed."""
    settings = get_settings()
    if file.content_type not in settings.allowed_file_types:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=(
                f"File type '{file.content_type}' is not supported. "
                f"Allowed types: {settings.allowed_file_types}"
            ),
        )


def _extract_last_ai_message(state: ConversationState) -> str:
    """Return the content of the last AI message in state."""
    for msg in reversed(state.get("messages", [])):
        if hasattr(msg, "type") and msg.type == "ai":
            return str(msg.content)
    return "I processed your request."


# ---------------------------------------------------------------------------
# POST /api/v1/chat
# ---------------------------------------------------------------------------


@router.post(
    "/chat",
    response_model=ChatResponse,
    status_code=status.HTTP_200_OK,
    summary="Send a message to the portfolio advisor",
    response_description="Agent reply, current portfolio state, and session metadata",
    responses={
        200: {
            "description": "Successful agent reply",
            "content": {
                "application/json": {
                    "example": {
                        "session_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
                        "message": (
                            "He encontrado 3 fondos de inversión en su estado de cuenta: "
                            "Credicorp Crecimiento (S/ 25,000), Interfondos Renta Fija (S/ 15,000), "
                            "y Sura Acciones Perú (USD 5,000). ¿Es correcto?"
                        ),
                        "portfolio_funds": [
                            {
                                "nombre": "Credicorp Crecimiento",
                                "gestora": "Credicorp Capital",
                                "monto": 25000.0,
                                "moneda": "PEN",
                            }
                        ],
                        "portfolio_confirmed": False,
                        "investigation_complete": False,
                    }
                }
            },
        }
    },
)
async def chat(
    session_id: str | None = Form(None, description="Existing session ID (omit to start a new conversation)"),
    message: str | None = Form(None, description="Text message from the investor"),
    files: list[UploadFile] = File(
        default=[],
        description="PDF or image files (account statements, fund fact-sheets). Allowed: PDF, PNG, JPG, WEBP.",
    ),
) -> ChatResponse:
    """Send a message (and optional file attachments) to the portfolio advisor agent.

    The agent maintains conversation state across calls within the same session.
    On the first call, omit ``session_id`` — the response will include the new ID
    for use in subsequent requests.

    **Typical conversation flow:**

    1. Upload account statement → agent extracts fund list.
    2. Correct or confirm the fund list via text messages.
    3. Confirm portfolio → agent investigates each fund and reports results.
    4. Call ``GET /chat/{session_id}/export`` to download the Excel report.

    At least one of ``message`` or ``files`` must be provided.
    """
    if not message and not files:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="At least one of 'message' or 'files' must be provided.",
        )

    # Validate file types
    for file in files:
        _validate_upload(file)

    sid, session = _get_or_create_session(session_id)

    # Build the human message (text + file names if present)
    message_content: str | list[Any]
    if files and message:
        file_names = [f.filename for f in files]
        message_content = f"{message} [Archivos adjuntos: {', '.join(file_names)}]"
    elif files:
        file_names = [f.filename for f in files]
        message_content = f"[Archivos adjuntos: {', '.join(file_names)}]"
    else:
        message_content = message or ""

    # Append the user message to the current state for the graph invocation
    # We pass the current state with the new human message; LangGraph merges it
    invoke_state: dict = dict(session)
    invoke_state["messages"] = [*session.get("messages", []), HumanMessage(content=message_content)]

    # Run the graph
    result_state: ConversationState = portfolio_graph.invoke(invoke_state)  # type: ignore[arg-type]

    # Persist the updated state
    _sessions[sid] = result_state

    # Build the history list for GET /history (simple role/content dicts)
    messages_for_history = []
    for msg in result_state.get("messages", []):
        if hasattr(msg, "type"):
            role = "user" if msg.type == "human" else "assistant"
            messages_for_history.append({"role": role, "content": str(msg.content)})

    # Store formatted messages for history endpoint
    _sessions[sid]["_history"] = messages_for_history  # type: ignore[typeddict-unknown-key]

    agent_reply = _extract_last_ai_message(result_state)

    # Convert TypedDict portfolio funds to serialisable dicts
    portfolio_funds_out = [
        {
            "nombre": f["nombre"],
            "gestora": f["gestora"],
            "monto": f.get("monto"),
            "moneda": f.get("moneda", "PEN"),
        }
        for f in result_state.get("portfolio_funds", [])
    ]

    return ChatResponse(
        session_id=sid,
        message=agent_reply,
        portfolio_funds=portfolio_funds_out,  # type: ignore[arg-type]
        portfolio_confirmed=result_state.get("portfolio_confirmed", False),
        investigation_complete=False,
    )


# ---------------------------------------------------------------------------
# GET /api/v1/chat/{session_id}/history
# ---------------------------------------------------------------------------


@router.get(
    "/chat/{session_id}/history",
    response_model=HistoryResponse,
    status_code=status.HTTP_200_OK,
    summary="Get conversation history",
    response_description="All messages in the session, ordered chronologically",
    responses={
        200: {
            "content": {
                "application/json": {
                    "example": {
                        "session_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
                        "messages": [
                            {"role": "user", "content": "Hola, quiero analizar mi portafolio."},
                            {"role": "assistant", "content": "¡Claro! Por favor suba su estado de cuenta."},
                        ],
                    }
                }
            }
        }
    },
)
async def get_history(session_id: str) -> HistoryResponse:
    """Return the full conversation history for a session.

    Messages are returned in chronological order with ``role`` set to
    ``"user"`` or ``"assistant"``.
    """
    if session_id not in _sessions:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Session '{session_id}' not found.",
        )

    session = _sessions[session_id]
    # Use the formatted history if available, otherwise build from state messages
    history = session.get("_history", [])  # type: ignore[typeddict-item]
    if not history:
        for msg in session.get("messages", []):
            if hasattr(msg, "type"):
                role = "user" if msg.type == "human" else "assistant"
                history.append({"role": role, "content": str(msg.content)})

    return HistoryResponse(
        session_id=session_id,
        messages=history,
    )
