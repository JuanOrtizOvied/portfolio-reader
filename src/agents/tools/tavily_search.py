"""Tavily web search tool for Peruvian investment fund research.

Wraps the TavilyClient with:
- Query templates oriented to Peruvian investment funds
- Known gestora domain mapping for targeted searches
- Session-level caching via ConversationState.web_search_cache
"""

from __future__ import annotations

import logging
from typing import Any

from src.core.config import get_settings
from src.prompts.extraction import KNOWN_MANAGER_DOMAINS

logger = logging.getLogger(__name__)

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

        # Cache miss — call Tavily
        try:
            if client is None:
                client = _build_tavily_client()

            response = client.search(
                query=query,
                max_results=max_results,
                search_depth="advanced",
                include_raw_content=False,
            )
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
