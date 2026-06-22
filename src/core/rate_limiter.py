"""Sliding-window rate limiter for external API calls.

Implements a simple in-process sliding-window counter using asyncio
primitives — no Redis or external service required.

Usage example:
    limiter = RateLimiter(requests_per_minute=50)

    @limiter.limit
    async def call_anthropic(...): ...

Or imperatively:
    await limiter.acquire()   # blocks until a slot is available
    result = call_api(...)
"""

from __future__ import annotations

import asyncio
import functools
import logging
import time
from collections import deque
from typing import Any, Callable, TypeVar

logger = logging.getLogger(__name__)

F = TypeVar("F", bound=Callable[..., Any])


class RateLimiter:
    """Async sliding-window rate limiter.

    Tracks the timestamps of the last N requests within a 60-second window.
    When the window is full, ``acquire()`` waits until the oldest request
    leaves the window before granting the next slot.

    Args:
        requests_per_minute: Maximum number of requests allowed per 60-second
            rolling window.
        name: Human-readable label used in log messages.
    """

    def __init__(self, requests_per_minute: int, name: str = "default") -> None:
        if requests_per_minute <= 0:
            raise ValueError("requests_per_minute must be a positive integer")
        self._rpm = requests_per_minute
        self._window = 60.0  # seconds
        self._timestamps: deque[float] = deque()
        self._lock = asyncio.Lock()
        self.name = name

    async def acquire(self) -> None:
        """Block until the rate-limit window has capacity for one more request."""
        async with self._lock:
            now = time.monotonic()

            # Evict entries outside the current 60-second window
            cutoff = now - self._window
            while self._timestamps and self._timestamps[0] <= cutoff:
                self._timestamps.popleft()

            if len(self._timestamps) >= self._rpm:
                # Oldest entry determines how long to wait
                wait_time = self._window - (now - self._timestamps[0])
                if wait_time > 0:
                    logger.debug(
                        "Rate limiter '%s' at capacity (%d/%d rpm). "
                        "Waiting %.2fs.",
                        self.name,
                        len(self._timestamps),
                        self._rpm,
                        wait_time,
                    )
                    await asyncio.sleep(wait_time)
                    # Re-check after sleeping
                    now = time.monotonic()
                    cutoff = now - self._window
                    while self._timestamps and self._timestamps[0] <= cutoff:
                        self._timestamps.popleft()

            self._timestamps.append(time.monotonic())

    def limit(self, func: F) -> F:
        """Decorator: apply this rate limiter to an async function."""

        @functools.wraps(func)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            await self.acquire()
            return await func(*args, **kwargs)

        return wrapper  # type: ignore[return-value]

    @property
    def current_usage(self) -> int:
        """Return the number of requests recorded in the current window."""
        now = time.monotonic()
        cutoff = now - self._window
        return sum(1 for ts in self._timestamps if ts > cutoff)


# ---------------------------------------------------------------------------
# Module-level singletons — configured from Settings at import time.
# Using a lazy factory avoids circular imports with config.py.
# ---------------------------------------------------------------------------

_anthropic_limiter: RateLimiter | None = None
_tavily_limiter: RateLimiter | None = None


def get_anthropic_limiter() -> RateLimiter:
    """Return the shared Anthropic rate limiter (created on first call)."""
    global _anthropic_limiter
    if _anthropic_limiter is None:
        from src.core.config import get_settings

        settings = get_settings()
        _anthropic_limiter = RateLimiter(
            requests_per_minute=settings.anthropic_rate_limit_rpm,
            name="anthropic",
        )
    return _anthropic_limiter


def get_tavily_limiter() -> RateLimiter:
    """Return the shared Tavily rate limiter (created on first call)."""
    global _tavily_limiter
    if _tavily_limiter is None:
        from src.core.config import get_settings

        settings = get_settings()
        _tavily_limiter = RateLimiter(
            requests_per_minute=settings.tavily_rate_limit_rpm,
            name="tavily",
        )
    return _tavily_limiter


__all__ = [
    "RateLimiter",
    "get_anthropic_limiter",
    "get_tavily_limiter",
]
