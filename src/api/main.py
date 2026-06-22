"""FastAPI application entry point.

Lifespan:
- Startup: attempt to connect to PostgreSQL and wire LangGraph's PostgresSaver.
  Falls back to in-memory state when the database is unavailable (dev mode).
- Shutdown: close the asyncpg connection pool gracefully.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.api.routes.chat import router as chat_router
from src.api.routes.export import router as export_router
from src.api.routes.websocket import router as ws_router
from src.core.config import get_settings

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan — startup and shutdown hooks.

    Startup sequence:
    1. Attempt to create the asyncpg connection pool.
    2. If successful, initialise LangGraph's PostgresSaver and rebuild the
       compiled graph with checkpointing enabled.
    3. If the database is unavailable (e.g., local dev without Docker),
       log a warning and continue with in-memory state.

    Shutdown sequence:
    1. Close the asyncpg pool cleanly.
    """
    from src.core.observability import configure_observability

    configure_observability()

    import src.agents.graph as graph_module
    from src.core.database import close_asyncpg_pool, get_asyncpg_pool

    try:
        pool = await get_asyncpg_pool()
        try:
            from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

            checkpointer = AsyncPostgresSaver(pool)
            await checkpointer.setup()
            graph_module.portfolio_graph = graph_module.build_graph(checkpointer=checkpointer)
            logger.info("LangGraph PostgresSaver checkpointing enabled.")
        except ImportError:
            logger.warning(
                "langgraph-checkpoint-postgres not installed — "
                "checkpointing disabled. Install with: "
                "uv add langgraph-checkpoint-postgres"
            )
    except Exception as exc:  # noqa: BLE001
        logger.warning(
            "Could not connect to PostgreSQL (%s). "
            "Running with in-memory state (no session recovery).",
            exc,
        )

    yield

    await close_asyncpg_pool()
    logger.info("Database connection pool closed.")


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Conversational portfolio advisor agent for Peruvian investment funds (fondos de inversión). "
            "Accepts uploaded account statements and fund fact-sheets (PDF / image), extracts the "
            "investor's portfolio, researches each fund via web search, and delivers a structured "
            "analysis with cited sources.\n\n"
            "## Authentication\n"
            "Currently no authentication is required. Production deployments should add an "
            "API key or OAuth2 layer.\n\n"
            "## Streaming\n"
            "Use the WebSocket endpoint `ws /api/v1/chat/{session_id}/stream` for real-time "
            "token streaming and investigation progress events.\n\n"
            "## File uploads\n"
            "Supported formats: `application/pdf`, `image/png`, `image/jpeg`, `image/webp`. "
            f"Maximum upload size: {settings.max_upload_size_mb} MB per file."
        ),
        lifespan=lifespan,
        openapi_tags=[
            {
                "name": "health",
                "description": "Service liveness and version checks.",
            },
            {
                "name": "chat",
                "description": (
                    "Main conversational interface. Send messages and file attachments, "
                    "retrieve conversation history, and manage sessions."
                ),
            },
            {
                "name": "export",
                "description": "Export the analysed portfolio to an Excel workbook (.xlsx).",
            },
            {
                "name": "websocket",
                "description": (
                    "WebSocket endpoint for streaming agent responses and live "
                    "investigation progress."
                ),
            },
        ],
        contact={
            "name": "Portfolio Advisor",
            "url": "https://github.com/JuanOrtizOvied/portfolio-reader",
        },
        license_info={"name": "MIT"},
    )

    # CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Routers
    app.include_router(chat_router, prefix="/api/v1")
    app.include_router(export_router, prefix="/api/v1")
    app.include_router(ws_router, prefix="/api/v1")

    # Health check
    @app.get(
        "/health",
        tags=["health"],
        summary="Health check",
        response_description="Service status and version",
        responses={
            200: {
                "description": "Service is running",
                "content": {
                    "application/json": {
                        "example": {"status": "ok", "version": "0.1.0"}
                    }
                },
            }
        },
    )
    async def health() -> dict[str, str]:
        """Return the current service status and version number."""
        return {"status": "ok", "version": settings.app_version}

    return app


app = create_app()
