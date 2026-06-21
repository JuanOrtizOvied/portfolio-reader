"""Simple in-process web search cache keyed by session and query.

This is replaced by a Redis or PostgreSQL-backed cache in Phase 6.

Two layers of caching:
1. WebSearchCache — a module-level singleton for cross-request caching within
   a single process (useful for local dev and testing).
2. State-based cache — the ConversationState.web_search_cache dict is the primary
   cache used by the INVESTIGATE node. It travels with the graph state so it is
   always scoped to the current session and survives across LangGraph invocations
   within that session. The Tavily tool reads/writes this dict directly (task 4.6).
"""

from __future__ import annotations

from typing import Any


class WebSearchCache:
    """Per-session LRU-style cache for Tavily search results."""

    def __init__(self) -> None:
        self._store: dict[str, dict[str, Any]] = {}

    def get(self, session_id: str, query: str) -> Any | None:
        return self._store.get(session_id, {}).get(query)

    def set(self, session_id: str, query: str, result: Any) -> None:
        if session_id not in self._store:
            self._store[session_id] = {}
        self._store[session_id][query] = result

    def clear_session(self, session_id: str) -> None:
        self._store.pop(session_id, None)


# Module-level singleton — fine for single-process dev; replace with Redis in prod.
web_search_cache = WebSearchCache()


# ---------------------------------------------------------------------------
# State-based cache helpers (task 4.6)
# Used by the INVESTIGATE node and fund_research sub-graph.
# The cache dict lives inside ConversationState.web_search_cache, keyed by
# query string so repeated queries within the same session are free.
# ---------------------------------------------------------------------------


def get_from_state_cache(state_cache: dict[str, Any], query: str) -> Any | None:
    """Return cached Tavily results for query from graph-state cache, or None."""
    return state_cache.get(query)


def set_in_state_cache(state_cache: dict[str, Any], query: str, results: Any) -> None:
    """Store Tavily results for query in the graph-state cache (mutates dict in-place)."""
    state_cache[query] = results
