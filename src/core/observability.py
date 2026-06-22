"""LangSmith observability setup.

LangChain/LangGraph reads these environment variables automatically:
  - LANGCHAIN_TRACING_V2=true  → enables tracing
  - LANGSMITH_API_KEY          → authenticates with LangSmith
  - LANGSMITH_PROJECT          → groups traces under a named project
  - LANGCHAIN_ENDPOINT         → defaults to https://api.smith.langchain.com

This module validates that the required env vars are present when tracing is
enabled, and logs a clear warning when they are missing so the application
continues to work without observability rather than failing at startup.

Usage (called once from the application lifespan):
    from src.core.observability import configure_observability
    configure_observability()
"""

from __future__ import annotations

import logging
import os

from src.core.config import get_settings

logger = logging.getLogger(__name__)


def configure_observability() -> None:
    """Configure LangSmith tracing from application settings.

    Reads settings and propagates the necessary environment variables.
    LangChain picks them up automatically — no additional SDK calls are needed.
    """
    settings = get_settings()

    if settings.langchain_tracing_v2:
        # Expose vars expected by the LangChain runtime
        os.environ.setdefault("LANGCHAIN_TRACING_V2", "true")
        os.environ.setdefault("LANGCHAIN_ENDPOINT", settings.langchain_endpoint)
        os.environ.setdefault("LANGSMITH_PROJECT", settings.langsmith_project)

        if not settings.langsmith_api_key:
            logger.warning(
                "LANGCHAIN_TRACING_V2 is enabled but LANGSMITH_API_KEY is empty. "
                "Traces will NOT be sent to LangSmith. "
                "Set LANGSMITH_API_KEY in your .env file."
            )
        else:
            os.environ.setdefault("LANGSMITH_API_KEY", settings.langsmith_api_key)
            logger.info(
                "LangSmith tracing enabled. Project: '%s', endpoint: '%s'.",
                settings.langsmith_project,
                settings.langchain_endpoint,
            )
    else:
        logger.debug("LangSmith tracing is disabled (LANGCHAIN_TRACING_V2=false).")
