"""Endpoint tests for Phase 1 — basic API surface.

Covers:
- GET /health
- POST /api/v1/chat (text only, file only, text + file, missing both)
- GET /api/v1/chat/{session_id}/history (existing and missing sessions)

All chat endpoint tests use the mock_portfolio_graph fixture to avoid
making real LLM API calls.
"""

from __future__ import annotations

import io

import pytest
from httpx import AsyncClient


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_health_returns_ok(client: AsyncClient) -> None:
    response = await client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert "version" in body


# ---------------------------------------------------------------------------
# POST /api/v1/chat
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_chat_with_text_message_creates_session(client: AsyncClient, mock_portfolio_graph) -> None:
    response = await client.post(
        "/api/v1/chat",
        data={"message": "I have funds in Credicorp and BBVA."},
    )
    assert response.status_code == 200
    body = response.json()
    assert "session_id" in body
    assert body["session_id"]
    assert "message" in body
    assert isinstance(body["message"], str)
    assert len(body["message"]) > 0


@pytest.mark.asyncio
async def test_chat_reuses_existing_session(client: AsyncClient, mock_portfolio_graph) -> None:
    # Create a session
    r1 = await client.post(
        "/api/v1/chat",
        data={"message": "Hello"},
    )
    assert r1.status_code == 200
    session_id = r1.json()["session_id"]

    # Reuse the session
    r2 = await client.post(
        "/api/v1/chat",
        data={"session_id": session_id, "message": "I also have Sura funds."},
    )
    assert r2.status_code == 200
    assert r2.json()["session_id"] == session_id


@pytest.mark.asyncio
async def test_chat_with_pdf_attachment(client: AsyncClient, mock_portfolio_graph) -> None:
    fake_pdf = io.BytesIO(b"%PDF-1.4 fake pdf content")
    response = await client.post(
        "/api/v1/chat",
        data={"message": "Here is my statement."},
        files={"files": ("statement.pdf", fake_pdf, "application/pdf")},
    )
    assert response.status_code == 200
    body = response.json()
    assert "session_id" in body
    # The graph (not a stub) handles file uploads — message comes from the agent node
    assert isinstance(body["message"], str)
    assert len(body["message"]) > 0


@pytest.mark.asyncio
async def test_chat_with_image_attachment(client: AsyncClient, mock_portfolio_graph) -> None:
    fake_png = io.BytesIO(b"\x89PNG\r\n\x1a\n fake png")
    response = await client.post(
        "/api/v1/chat",
        data={},
        files={"files": ("screenshot.png", fake_png, "image/png")},
    )
    assert response.status_code == 200
    body = response.json()
    assert "session_id" in body


@pytest.mark.asyncio
async def test_chat_without_message_or_files_returns_422(client: AsyncClient) -> None:
    response = await client.post("/api/v1/chat", data={})
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_chat_with_unsupported_file_type_returns_415(client: AsyncClient) -> None:
    fake_zip = io.BytesIO(b"PK fake zip")
    response = await client.post(
        "/api/v1/chat",
        data={"message": "Here is a zip."},
        files={"files": ("archive.zip", fake_zip, "application/zip")},
    )
    assert response.status_code == 415


@pytest.mark.asyncio
async def test_chat_response_includes_portfolio_fields(client: AsyncClient, mock_portfolio_graph) -> None:
    response = await client.post(
        "/api/v1/chat",
        data={"message": "Hello"},
    )
    assert response.status_code == 200
    body = response.json()
    assert "portfolio_funds" in body
    assert isinstance(body["portfolio_funds"], list)
    assert "portfolio_confirmed" in body
    assert "investigation_complete" in body


# ---------------------------------------------------------------------------
# GET /api/v1/chat/{session_id}/history
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_history_returns_messages_for_existing_session(client: AsyncClient, mock_portfolio_graph) -> None:
    # Create a session with two turns
    r1 = await client.post("/api/v1/chat", data={"message": "Hi"})
    session_id = r1.json()["session_id"]

    await client.post(
        "/api/v1/chat",
        data={"session_id": session_id, "message": "I have Credicorp Crecimiento."},
    )

    history_response = await client.get(f"/api/v1/chat/{session_id}/history")
    assert history_response.status_code == 200
    body = history_response.json()
    assert body["session_id"] == session_id
    assert isinstance(body["messages"], list)
    # Each turn produces at least 1 user + 1 assistant message
    assert len(body["messages"]) >= 2


@pytest.mark.asyncio
async def test_history_returns_404_for_unknown_session(client: AsyncClient) -> None:
    response = await client.get("/api/v1/chat/nonexistent-session-id/history")
    assert response.status_code == 404
