"""Retry and fallback utilities for external API calls.

Uses ``tenacity`` for declarative retry logic with exponential back-off.

Retry policies:
- ``llm_retry``:    3 attempts, 2-16 s back-off, on transient HTTP/network errors.
- ``search_retry``: 3 attempts, 1-8 s back-off, on transient HTTP/network errors.

Fallback helpers:
- ``with_fallback``: Try a primary async callable; on exhaustion, run a fallback.

Usage example:
    from src.core.resilience import llm_retry, with_fallback

    @llm_retry
    async def call_claude(...): ...

    result = await with_fallback(call_claude, fallback_call_gpt4o, ...)
"""

from __future__ import annotations

import logging
from typing import Any, Callable, TypeVar

from tenacity import (
    RetryError,
    before_sleep_log,
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

logger = logging.getLogger(__name__)

F = TypeVar("F", bound=Callable[..., Any])

# ---------------------------------------------------------------------------
# Retryable exception types
# ---------------------------------------------------------------------------

try:
    import httpx

    _HTTP_ERRORS: tuple[type[Exception], ...] = (
        httpx.TimeoutException,
        httpx.NetworkError,
        httpx.HTTPStatusError,
    )
except ImportError:  # pragma: no cover
    _HTTP_ERRORS = (OSError, TimeoutError)

try:
    from anthropic import APIConnectionError, APITimeoutError, RateLimitError

    _ANTHROPIC_ERRORS: tuple[type[Exception], ...] = (
        APIConnectionError,
        APITimeoutError,
        RateLimitError,
    )
except ImportError:  # pragma: no cover
    _ANTHROPIC_ERRORS = ()

_RETRYABLE_ERRORS: tuple[type[Exception], ...] = (
    *_HTTP_ERRORS,
    *_ANTHROPIC_ERRORS,
    ConnectionError,
    TimeoutError,
    OSError,
)


# ---------------------------------------------------------------------------
# Retry decorators
# ---------------------------------------------------------------------------

llm_retry = retry(
    reraise=True,
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=2, min=2, max=16),
    retry=retry_if_exception_type(_RETRYABLE_ERRORS),
    before_sleep=before_sleep_log(logger, logging.WARNING),
)
"""Retry decorator for LLM calls (Anthropic, VLM).

3 attempts with 2→4→8 second exponential back-off.
Re-raises the last exception on exhaustion.
"""

search_retry = retry(
    reraise=True,
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=8),
    retry=retry_if_exception_type(_RETRYABLE_ERRORS),
    before_sleep=before_sleep_log(logger, logging.WARNING),
)
"""Retry decorator for external search calls (Tavily).

3 attempts with 1→2→4 second exponential back-off.
Re-raises the last exception on exhaustion.
"""


# ---------------------------------------------------------------------------
# Async fallback helper
# ---------------------------------------------------------------------------


async def with_fallback(
    primary: Callable[..., Any],
    fallback: Callable[..., Any],
    *args: Any,
    **kwargs: Any,
) -> Any:
    """Try ``primary(*args, **kwargs)``; on failure run ``fallback(*args, **kwargs)``.

    Both callables may be async (coroutine functions) or sync.
    If the primary is decorated with a tenacity ``retry``, all retry
    attempts are exhausted before falling back.

    Args:
        primary:  First callable to try.
        fallback: Callable to run when primary raises any exception.
        *args, **kwargs: Forwarded to both callables.

    Returns:
        Result of the first callable that succeeds.

    Raises:
        Exception: If *both* primary and fallback fail, the fallback exception
            is re-raised.
    """
    import asyncio

    try:
        result = primary(*args, **kwargs)
        if asyncio.iscoroutine(result):
            return await result
        return result
    except (RetryError, Exception) as exc:
        logger.warning(
            "Primary callable '%s' failed (%s). Trying fallback '%s'.",
            getattr(primary, "__name__", repr(primary)),
            exc,
            getattr(fallback, "__name__", repr(fallback)),
        )

    result = fallback(*args, **kwargs)
    if asyncio.iscoroutine(result):
        return await result
    return result


__all__ = [
    "llm_retry",
    "search_retry",
    "with_fallback",
]
