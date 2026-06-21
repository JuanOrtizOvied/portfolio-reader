"""Shared pytest fixtures."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
from httpx import ASGITransport, AsyncClient
from langchain_core.messages import AIMessage, HumanMessage

from src.api.main import app


@pytest.fixture
async def client() -> AsyncClient:  # type: ignore[misc]
    """Async HTTP client pointed at the FastAPI app (no real network calls)."""
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://testserver",
    ) as ac:
        yield ac


def _make_graph_result(user_message: str = "", ai_reply: str = "I can help with your portfolio.") -> dict:
    """Build a minimal ConversationState dict that portfolio_graph.invoke can return."""
    return {
        "messages": [
            HumanMessage(content=user_message),
            AIMessage(content=ai_reply),
        ],
        "uploaded_documents": [],
        "portfolio_funds": [],
        "portfolio_confirmed": False,
        "fund_analyses": [],
        "investigation_progress": {},
        "intent": "general_chat",
        "session_id": "test-session",
        "web_search_cache": {},
    }


@pytest.fixture(autouse=False)
def mock_portfolio_graph():
    """Patch portfolio_graph.invoke so endpoint tests never call real LLM APIs."""
    with patch("src.api.routes.chat.portfolio_graph") as mock_graph:
        mock_graph.invoke.side_effect = lambda state, **kwargs: _make_graph_result(
            user_message=str(state.get("messages", [{}])[-1].content) if state.get("messages") else "",
            ai_reply="I can help with your portfolio.",
        )
        yield mock_graph
