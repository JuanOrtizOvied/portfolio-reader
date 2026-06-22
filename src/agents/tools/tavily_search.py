"""Tavily web search tool for Peruvian investment fund research.

Wraps the TavilyClient with:
- Query templates oriented to Peruvian investment funds
- Known gestora domain mapping for targeted searches
- Session-level caching via ConversationState.web_search_cache
- Retry logic via tenacity (search_retry from core.resilience)
- Synchronous rate-limiter tracking (best-effort, from non-async callers)
"""

from __future__ import annotations

import logging
import threading
import time
from collections import deque
from typing import Any

from src.core.config import get_settings
from src.core.resilience import search_retry
from src.prompts.extraction import KNOWN_MANAGER_DOMAINS

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Synchronous token-bucket rate limiter for the Tavily client
# (The async RateLimiter in core.rate_limiter is for async callers;
#  Tavily calls are currently synchronous within LangGraph node threads.)
# ---------------------------------------------------------------------------


class _SyncRateLimiter:
    """Thread-safe sliding-window rate limiter for synchronous callers."""

    def __init__(self, requests_per_minute: int, name: str = "default") -> None:
        self._rpm = requests_per_minute
        self._window = 60.0
        self._timestamps: deque[float] = deque()
        self._lock = threading.Lock()
        self.name = name

    def acquire(self) -> None:
        with self._lock:
            now = time.monotonic()
            cutoff = now - self._window
            while self._timestamps and self._timestamps[0] <= cutoff:
                self._timestamps.popleft()

            if len(self._timestamps) >= self._rpm:
                wait_time = self._window - (now - self._timestamps[0])
                if wait_time > 0:
                    logger.debug(
                        "Sync rate limiter '%s' at capacity. Waiting %.2fs.",
                        self.name,
                        wait_time,
                    )
                    time.sleep(wait_time)
                    now = time.monotonic()
                    cutoff = now - self._window
                    while self._timestamps and self._timestamps[0] <= cutoff:
                        self._timestamps.popleft()

            self._timestamps.append(time.monotonic())


_tavily_sync_limiter: _SyncRateLimiter | None = None


def _get_sync_limiter() -> _SyncRateLimiter:
    global _tavily_sync_limiter
    if _tavily_sync_limiter is None:
        settings = get_settings()
        _tavily_sync_limiter = _SyncRateLimiter(
            requests_per_minute=settings.tavily_rate_limit_rpm,
            name="tavily-sync",
        )
    return _tavily_sync_limiter


# ---------------------------------------------------------------------------
# Search query templates (Req-9 from web-search.md)
# ---------------------------------------------------------------------------

_QUERY_TEMPLATES: list[str] = [
    '"{fund_name}" "{gestora}" ficha técnica',
    '"{fund_name}" comisión administración',
    '"{fund_name}" composición cartera',
    'site:smv.gob.pe "{fund_name}"',
]


def build_search_queries(fund_name: str, gestora: str) -> list[str]:
    """Generate a list of Tavily search queries for a given fund.

    Args:
        fund_name: Name of the fund.
        gestora: Asset management company.

    Returns:
        List of search query strings.
    """
    queries: list[str] = []

    for template in _QUERY_TEMPLATES:
        queries.append(template.format(fund_name=fund_name, gestora=gestora))

    # Add gestora-specific site search if domain is known
    domain = KNOWN_MANAGER_DOMAINS.get(gestora)
    if domain:
        queries.append(f'site:{domain} "{fund_name}"')

    return queries


# ---------------------------------------------------------------------------
# Tavily client wrapper
# ---------------------------------------------------------------------------


def _build_tavily_client():
    """Build a TavilyClient using the configured API key."""
    from tavily import TavilyClient  # type: ignore[import]

    settings = get_settings()
    if not settings.tavily_api_key:
        raise ValueError(
            "TAVILY_API_KEY is not configured. "
            "Set it in your .env file or environment variables."
        )
    return TavilyClient(api_key=settings.tavily_api_key)


@search_retry
def _call_tavily(client: Any, query: str, max_results: int) -> dict[str, Any]:
    """Execute a single Tavily search with retry and rate limiting.

    Decorated with ``search_retry`` for automatic exponential back-off on
    transient network/HTTP errors.

    Args:
        client: TavilyClient instance.
        query: Search query string.
        max_results: Maximum number of results to return.

    Returns:
        Raw Tavily response dict with a ``results`` key.
    """
    _get_sync_limiter().acquire()
    return client.search(
        query=query,
        max_results=max_results,
        search_depth="advanced",
        include_raw_content=False,
    )


def search_fund_web(
    fund_name: str,
    gestora: str,
    cache: dict[str, Any],
    max_results: int = 5,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Search for fund information via Tavily, using per-session cache.

    Args:
        fund_name: Name of the fund to research.
        gestora: Asset management company.
        cache: The web_search_cache dict from ConversationState (mutated in-place).
        max_results: Maximum results per query.

    Returns:
        Tuple of (combined_results, updated_cache).
        combined_results is a list of dicts with keys: url, content, score.
    """
    queries = build_search_queries(fund_name, gestora)
    all_results: list[dict[str, Any]] = []
    seen_urls: set[str] = set()

    client = None  # Lazy-init to avoid errors when API key is absent during tests

    for query in queries:
        # Task 4.6 — check cache first
        if query in cache:
            cached = cache[query]
            logger.debug("Cache hit for query: %s", query)
            _merge_results(cached, all_results, seen_urls)
            continue

        # Cache miss — call Tavily with rate limiting and retry
        try:
            if client is None:
                client = _build_tavily_client()

            response = _call_tavily(client, query, max_results)
            results: list[dict[str, Any]] = response.get("results", [])

            # Normalize to uniform shape
            normalized = [
                {
                    "url": r.get("url", ""),
                    "content": r.get("content", ""),
                    "score": r.get("score", 0.0),
                    "query": query,
                }
                for r in results
            ]

            # Store in cache (task 4.6)
            cache[query] = normalized
            logger.debug("Cached %d results for query: %s", len(normalized), query)

            _merge_results(normalized, all_results, seen_urls)

        except Exception as exc:
            logger.warning("Tavily search failed for query '%s': %s", query, exc)
            # Continue with other queries — partial results are acceptable

    # Sort by score descending
    all_results.sort(key=lambda r: r.get("score", 0.0), reverse=True)

    return all_results, cache


def _merge_results(
    new_results: list[dict[str, Any]],
    accumulator: list[dict[str, Any]],
    seen_urls: set[str],
) -> None:
    """Add new_results to accumulator, deduplicating by URL."""
    for r in new_results:
        url = r.get("url", "")
        if url and url not in seen_urls:
            seen_urls.add(url)
            accumulator.append(r)


__all__ = [
    "build_search_queries",
    "search_fund_web",
]
