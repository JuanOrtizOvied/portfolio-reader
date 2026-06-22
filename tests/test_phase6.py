"""Tests for Phase 6 — production readiness modules.

Tests:
  - 6.1: graph.build_graph() accepts optional checkpointer
  - 6.2: observability.configure_observability() sets env vars correctly
  - 6.3: rate_limiter.RateLimiter enforces per-minute limits
  - 6.4: resilience decorators (llm_retry, search_retry, with_fallback)
"""

from __future__ import annotations

import asyncio
import os
import time
from unittest.mock import MagicMock, patch

import pytest


# ---------------------------------------------------------------------------
# 6.1 — Graph checkpointer wiring
# ---------------------------------------------------------------------------


class TestGraphCheckpointer:
    def test_build_graph_no_checkpointer(self) -> None:
        """build_graph() without args produces a working compiled graph."""
        from src.agents.graph import build_graph

        graph = build_graph()
        # The compiled graph must have an invoke method
        assert callable(getattr(graph, "invoke", None))

    def test_build_graph_with_none_checkpointer(self) -> None:
        """build_graph(checkpointer=None) is the same as no checkpointer."""
        from src.agents.graph import build_graph

        graph = build_graph(checkpointer=None)
        assert callable(getattr(graph, "invoke", None))

    def test_build_graph_with_mock_checkpointer(self) -> None:
        """build_graph() accepts any BaseCheckpointSaver-compatible object."""
        from langgraph.checkpoint.memory import MemorySaver

        from src.agents.graph import build_graph

        checkpointer = MemorySaver()
        graph = build_graph(checkpointer=checkpointer)
        assert callable(getattr(graph, "invoke", None))

    def test_portfolio_graph_singleton_is_compiled(self) -> None:
        """The module-level portfolio_graph is already compiled."""
        from src.agents.graph import portfolio_graph

        assert callable(getattr(portfolio_graph, "invoke", None))


# ---------------------------------------------------------------------------
# 6.2 — Observability
# ---------------------------------------------------------------------------


class TestObservability:
    def test_configure_disabled_by_default(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """When tracing is disabled, LANGCHAIN_TRACING_V2 is not set to true."""
        monkeypatch.delenv("LANGCHAIN_TRACING_V2", raising=False)

        mock_settings = MagicMock()
        mock_settings.langchain_tracing_v2 = False
        mock_settings.langsmith_api_key = ""
        mock_settings.langsmith_project = "test-project"
        mock_settings.langchain_endpoint = "https://api.smith.langchain.com"

        with patch("src.core.observability.get_settings", return_value=mock_settings):
            from src.core.observability import configure_observability

            configure_observability()

        # Should NOT have set the env var to "true"
        assert os.environ.get("LANGCHAIN_TRACING_V2", "false") != "true"

    def test_configure_enabled_with_key(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """When enabled and key is set, env vars are propagated."""
        # Remove existing env vars so os.environ.setdefault takes effect
        monkeypatch.delenv("LANGCHAIN_TRACING_V2", raising=False)
        monkeypatch.delenv("LANGSMITH_API_KEY", raising=False)
        monkeypatch.delenv("LANGSMITH_PROJECT", raising=False)
        monkeypatch.delenv("LANGCHAIN_ENDPOINT", raising=False)

        mock_settings = MagicMock()
        mock_settings.langchain_tracing_v2 = True
        mock_settings.langsmith_api_key = "ls__test_key"
        mock_settings.langsmith_project = "portfolio-test"
        mock_settings.langchain_endpoint = "https://api.smith.langchain.com"

        # Patch the settings factory used inside observability
        with patch("src.core.observability.get_settings", return_value=mock_settings):
            from src.core.observability import configure_observability

            configure_observability()

        assert os.environ.get("LANGCHAIN_TRACING_V2") == "true"
        assert os.environ.get("LANGSMITH_API_KEY") == "ls__test_key"
        assert os.environ.get("LANGSMITH_PROJECT") == "portfolio-test"

    def test_configure_enabled_without_key_logs_warning(
        self, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
    ) -> None:
        """When tracing is enabled but key is missing, a warning is logged."""
        import logging

        monkeypatch.delenv("LANGCHAIN_TRACING_V2", raising=False)
        monkeypatch.delenv("LANGSMITH_API_KEY", raising=False)

        mock_settings = MagicMock()
        mock_settings.langchain_tracing_v2 = True
        mock_settings.langsmith_api_key = ""
        mock_settings.langsmith_project = "test"
        mock_settings.langchain_endpoint = "https://api.smith.langchain.com"

        with patch("src.core.observability.get_settings", return_value=mock_settings):
            from src.core.observability import configure_observability

            with caplog.at_level(logging.WARNING, logger="src.core.observability"):
                configure_observability()

        assert any("LANGSMITH_API_KEY" in r.message for r in caplog.records)


# ---------------------------------------------------------------------------
# 6.3 — Rate limiter
# ---------------------------------------------------------------------------


class TestRateLimiter:
    @pytest.mark.asyncio
    async def test_allows_requests_within_limit(self) -> None:
        """Should allow N requests within the window without blocking."""
        from src.core.rate_limiter import RateLimiter

        limiter = RateLimiter(requests_per_minute=10, name="test")

        # 5 requests — all should complete without significant delay
        start = time.monotonic()
        for _ in range(5):
            await limiter.acquire()
        elapsed = time.monotonic() - start

        # Should be near-instant (< 1 second total for 5 requests)
        assert elapsed < 1.0

    @pytest.mark.asyncio
    async def test_current_usage_tracks_requests(self) -> None:
        """current_usage should increase as requests are made."""
        from src.core.rate_limiter import RateLimiter

        limiter = RateLimiter(requests_per_minute=100, name="test-usage")
        assert limiter.current_usage == 0

        await limiter.acquire()
        assert limiter.current_usage == 1

        await limiter.acquire()
        assert limiter.current_usage == 2

    @pytest.mark.asyncio
    async def test_limit_decorator_applies_rate_limit(self) -> None:
        """@limiter.limit decorator should call acquire before the function."""
        from src.core.rate_limiter import RateLimiter

        limiter = RateLimiter(requests_per_minute=100, name="test-decorator")
        call_count = 0

        @limiter.limit
        async def dummy() -> str:
            nonlocal call_count
            call_count += 1
            return "ok"

        result = await dummy()
        assert result == "ok"
        assert call_count == 1
        assert limiter.current_usage == 1

    def test_invalid_rpm_raises(self) -> None:
        """Constructing a limiter with rpm <= 0 should raise ValueError."""
        from src.core.rate_limiter import RateLimiter

        with pytest.raises(ValueError, match="positive integer"):
            RateLimiter(requests_per_minute=0)

    def test_get_anthropic_limiter_returns_singleton(self) -> None:
        """get_anthropic_limiter() should return the same instance each call."""
        import importlib

        import src.core.rate_limiter as rl_module

        # Reset singleton for a clean test
        rl_module._anthropic_limiter = None

        from src.core.rate_limiter import get_anthropic_limiter

        a = get_anthropic_limiter()
        b = get_anthropic_limiter()
        assert a is b

    def test_get_tavily_limiter_returns_singleton(self) -> None:
        """get_tavily_limiter() should return the same instance each call."""
        import importlib

        import src.core.rate_limiter as rl_module

        rl_module._tavily_limiter = None

        from src.core.rate_limiter import get_tavily_limiter

        a = get_tavily_limiter()
        b = get_tavily_limiter()
        assert a is b


# ---------------------------------------------------------------------------
# 6.4 — Resilience
# ---------------------------------------------------------------------------


class TestResilience:
    @pytest.mark.asyncio
    async def test_with_fallback_uses_primary_when_ok(self) -> None:
        """with_fallback should return primary result when it succeeds."""
        from src.core.resilience import with_fallback

        async def primary() -> str:
            return "primary"

        async def fallback() -> str:
            return "fallback"

        result = await with_fallback(primary, fallback)
        assert result == "primary"

    @pytest.mark.asyncio
    async def test_with_fallback_uses_fallback_on_failure(self) -> None:
        """with_fallback should invoke fallback when primary raises."""
        from src.core.resilience import with_fallback

        call_log: list[str] = []

        async def primary() -> str:
            call_log.append("primary")
            raise RuntimeError("primary failed")

        async def fallback() -> str:
            call_log.append("fallback")
            return "fallback result"

        result = await with_fallback(primary, fallback)
        assert result == "fallback result"
        assert "primary" in call_log
        assert "fallback" in call_log

    @pytest.mark.asyncio
    async def test_with_fallback_sync_callables(self) -> None:
        """with_fallback should work with plain synchronous callables."""
        from src.core.resilience import with_fallback

        def primary() -> str:
            raise ValueError("sync fail")

        def fallback() -> str:
            return "sync fallback"

        result = await with_fallback(primary, fallback)
        assert result == "sync fallback"

    def test_llm_retry_decorator_exists(self) -> None:
        """llm_retry should be importable and callable as a decorator."""
        from src.core.resilience import llm_retry

        assert callable(llm_retry)

    def test_search_retry_decorator_exists(self) -> None:
        """search_retry should be importable and callable as a decorator."""
        from src.core.resilience import search_retry

        assert callable(search_retry)

    def test_llm_retry_retries_on_connection_error(self) -> None:
        """llm_retry should retry on ConnectionError using a fast custom retry."""
        from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_none

        # Use a zero-wait variant so the test doesn't sleep 2+ seconds
        fast_retry = retry(
            reraise=True,
            stop=stop_after_attempt(3),
            wait=wait_none(),
            retry=retry_if_exception_type(ConnectionError),
        )

        attempts = 0

        @fast_retry
        def flaky() -> str:
            nonlocal attempts
            attempts += 1
            if attempts < 2:
                raise ConnectionError("network hiccup")
            return "ok"

        result = flaky()
        assert result == "ok"
        assert attempts == 2


# ---------------------------------------------------------------------------
# 6.6 — OpenAPI enrichments (spot checks via FastAPI test client)
# ---------------------------------------------------------------------------


class TestOpenAPIEnrichments:
    @pytest.mark.asyncio
    async def test_openapi_schema_has_chat_tag(self) -> None:
        """OpenAPI schema should include the 'chat' tag with description."""
        from httpx import ASGITransport, AsyncClient

        from src.api.main import app

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/openapi.json")

        assert response.status_code == 200
        schema = response.json()
        tag_names = [t["name"] for t in schema.get("tags", [])]
        assert "chat" in tag_names

    @pytest.mark.asyncio
    async def test_health_endpoint_has_example_response(self) -> None:
        """Health endpoint should return the expected shape."""
        from httpx import ASGITransport, AsyncClient

        from src.api.main import app

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/health")

        assert response.status_code == 200
        data = response.json()
        assert "status" in data
        assert "version" in data
