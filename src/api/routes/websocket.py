"""WebSocket endpoint for streaming responses and investigation progress.

Task 5.4: Implements ws /api/v1/chat/{session_id}/stream.

Protocol (JSON messages):
  Client → Server:  {"message": "user text here"}
  Server → Client:
    {"type": "token",    "content": "partial text..."}   — streaming token
    {"type": "progress", "fund": "Fund Name", "status": "in_progress", "pct": 0.5}
    {"type": "done",     "content": "full response"}
    {"type": "error",    "content": "error description"}
"""

from __future__ import annotations

import asyncio
import json
import logging
import uuid
from typing import Any

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from langchain_core.messages import AIMessage, HumanMessage

from src.agents.graph import portfolio_graph
from src.agents.state import ConversationState

logger = logging.getLogger(__name__)

router = APIRouter(tags=["websocket"])


# ---------------------------------------------------------------------------
# Session helpers — shared with the chat router's _sessions store
# ---------------------------------------------------------------------------


def _get_sessions() -> dict:
    """Lazy import to avoid circular dependency."""
    from src.api.routes.chat import _sessions  # noqa: PLC0415

    return _sessions


def _get_or_create_session(session_id: str) -> tuple[str, ConversationState]:
    """Return an existing session or initialise a new one."""
    sessions = _get_sessions()

    if session_id in sessions:
        return session_id, sessions[session_id]

    new_state: ConversationState = {
        "messages": [],
        "uploaded_documents": [],
        "portfolio_funds": [],
        "portfolio_confirmed": False,
        "fund_analyses": [],
        "investigation_progress": {},
        "intent": "general_chat",
        "session_id": session_id,
        "web_search_cache": {},
    }
    sessions[session_id] = new_state
    return session_id, new_state


def _persist_session(session_id: str, state: ConversationState) -> None:
    """Write updated state back to the in-memory store."""
    sessions = _get_sessions()
    sessions[session_id] = state


# ---------------------------------------------------------------------------
# Message helpers
# ---------------------------------------------------------------------------


async def _send_json(ws: WebSocket, payload: dict[str, Any]) -> None:
    """Send a JSON message to the WebSocket client."""
    await ws.send_text(json.dumps(payload, ensure_ascii=False))


async def _send_progress(
    ws: WebSocket,
    fund_name: str,
    status: str,
    pct: float,
) -> None:
    """Send an investigation progress update."""
    await _send_json(
        ws,
        {"type": "progress", "fund": fund_name, "status": status, "pct": round(pct, 2)},
    )


async def _run_graph_async(
    state: dict,
) -> ConversationState:
    """Run portfolio_graph.invoke in a thread pool to avoid blocking the event loop."""
    loop = asyncio.get_event_loop()
    result = await loop.run_in_executor(None, portfolio_graph.invoke, state)
    return result  # type: ignore[return-value]


# ---------------------------------------------------------------------------
# WebSocket endpoint
# ---------------------------------------------------------------------------


@router.websocket("/chat/{session_id}/stream")
async def websocket_stream(ws: WebSocket, session_id: str) -> None:
    """WebSocket endpoint for streaming agent responses.

    Lifecycle:
    1. Accept the connection.
    2. Wait for incoming text messages (JSON with {"message": "..."}).
    3. Run the agent graph asynchronously.
    4. Send investigation progress updates while the graph is running.
    5. Stream the final AI response token-by-token (simulated chunking for now).
    6. Send {"type": "done", "content": "<full response>"}.
    7. Handle disconnections and errors gracefully.
    """
    await ws.accept()
    logger.info("WebSocket connection accepted for session: %s", session_id)

    # Ensure session exists
    _, session = _get_or_create_session(session_id)

    try:
        while True:
            # Wait for a message from the client
            try:
                raw = await ws.receive_text()
            except WebSocketDisconnect:
                logger.info("Client disconnected: %s", session_id)
                break

            # Parse the incoming message
            try:
                data = json.loads(raw)
            except json.JSONDecodeError:
                await _send_json(ws, {"type": "error", "content": "Invalid JSON payload."})
                continue

            user_text = data.get("message", "").strip()
            if not user_text:
                await _send_json(ws, {"type": "error", "content": "Empty message received."})
                continue

            # Build invocation state
            _, current_session = _get_or_create_session(session_id)
            invoke_state: dict = dict(current_session)
            invoke_state["messages"] = [
                *current_session.get("messages", []),
                HumanMessage(content=user_text),
            ]

            # Send acknowledgement before running the graph
            await _send_json(ws, {"type": "token", "content": ""})

            # Run the graph in a background thread
            funds = invoke_state.get("portfolio_funds", [])
            total_funds = len(funds)

            try:
                # Send progress placeholders if investigation will likely run
                if invoke_state.get("portfolio_confirmed") and total_funds > 0:
                    for idx, fund in enumerate(funds):
                        fund_name = fund.get("nombre", f"Fondo {idx + 1}")
                        pct = idx / total_funds
                        await _send_progress(ws, fund_name, "in_progress", pct)
                        await asyncio.sleep(0)  # yield to event loop

                result_state = await _run_graph_async(invoke_state)

                # Update session store
                _persist_session(session_id, result_state)

                # Extract the last AI message
                ai_reply = ""
                for msg in reversed(result_state.get("messages", [])):
                    if hasattr(msg, "type") and msg.type == "ai":
                        ai_reply = str(msg.content)
                        break

                # Send investigation progress completions if applicable
                updated_progress = result_state.get("investigation_progress", {})
                for fund_name, status_val in updated_progress.items():
                    if status_val == "done":
                        await _send_progress(ws, fund_name, "done", 1.0)
                        await asyncio.sleep(0)

                # Stream the reply in chunks (simulate token streaming)
                chunk_size = 20
                for start in range(0, len(ai_reply), chunk_size):
                    chunk = ai_reply[start : start + chunk_size]
                    await _send_json(ws, {"type": "token", "content": chunk})
                    await asyncio.sleep(0.01)  # small delay to simulate streaming

                # Send the done signal with the full response
                await _send_json(ws, {"type": "done", "content": ai_reply})

            except Exception as exc:
                logger.error(
                    "Error processing WebSocket message for session '%s': %s",
                    session_id,
                    exc,
                    exc_info=True,
                )
                await _send_json(
                    ws,
                    {
                        "type": "error",
                        "content": "An error occurred while processing your request. Please try again.",
                    },
                )

    except WebSocketDisconnect:
        logger.info("WebSocket disconnected for session: %s", session_id)
    except Exception as exc:
        logger.error("Unexpected WebSocket error for session '%s': %s", session_id, exc, exc_info=True)
        try:
            await _send_json(ws, {"type": "error", "content": "Connection error. Please reconnect."})
        except Exception:
            pass  # Client already gone
    finally:
        logger.info("WebSocket closed for session: %s", session_id)


__all__ = ["router"]
