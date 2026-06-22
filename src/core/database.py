"""Async PostgreSQL database setup with SQLAlchemy and asyncpg connection pool.

Provides two layers:
- SQLAlchemy async engine/session — for ORM queries.
- Raw asyncpg pool — consumed by LangGraph's PostgresSaver checkpointer.
"""

from __future__ import annotations

import asyncpg
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from src.core.config import get_settings


class Base(DeclarativeBase):
    """Base class for all ORM models."""


_engine: AsyncEngine | None = None
_session_factory: async_sessionmaker[AsyncSession] | None = None
_asyncpg_pool: asyncpg.Pool | None = None


def get_engine() -> AsyncEngine:
    """Return (and lazily create) the async SQLAlchemy engine."""
    global _engine
    if _engine is None:
        settings = get_settings()
        _engine = create_async_engine(
            settings.database_url,
            echo=settings.debug,
            pool_pre_ping=True,
        )
    return _engine


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    """Return (and lazily create) the async session factory."""
    global _session_factory
    if _session_factory is None:
        _session_factory = async_sessionmaker(
            bind=get_engine(),
            expire_on_commit=False,
            class_=AsyncSession,
        )
    return _session_factory


async def get_db() -> AsyncSession:  # type: ignore[misc]
    """FastAPI dependency that yields a database session."""
    async with get_session_factory()() as session:
        yield session


def _build_asyncpg_dsn(database_url: str) -> str:
    """Convert SQLAlchemy DSN (postgresql+asyncpg://…) to plain asyncpg DSN."""
    return database_url.replace("postgresql+asyncpg://", "postgresql://")


async def get_asyncpg_pool() -> asyncpg.Pool:
    """Return (and lazily create) the raw asyncpg connection pool.

    Used by LangGraph's PostgresSaver for conversation checkpointing.
    Raises RuntimeError if the database is unreachable — callers should
    catch this and fall back to in-memory state when running locally
    without a database.
    """
    global _asyncpg_pool
    if _asyncpg_pool is None:
        settings = get_settings()
        dsn = _build_asyncpg_dsn(settings.database_url)
        _asyncpg_pool = await asyncpg.create_pool(
            dsn=dsn,
            min_size=2,
            max_size=10,
            command_timeout=30,
        )
    return _asyncpg_pool


async def close_asyncpg_pool() -> None:
    """Close the raw asyncpg pool — called on application shutdown."""
    global _asyncpg_pool
    if _asyncpg_pool is not None:
        await _asyncpg_pool.close()
        _asyncpg_pool = None
