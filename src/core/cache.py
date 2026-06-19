"""Simple in-process web search cache keyed by session and query.

This is replaced by a Redis or PostgreSQL-backed cache in Phase 6.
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
