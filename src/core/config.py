"""Application configuration via pydantic-settings."""

from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All configuration is read from environment variables (or a .env file)."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # --- Application ---
    app_name: str = "Portfolio Advisor"
    app_version: str = "0.1.0"
    debug: bool = False

    # --- CORS ---
    cors_origins: list[str] = ["http://localhost:3000", "http://localhost:8000"]

    # --- Database ---
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/portfolio"

    # --- LLM ---
    anthropic_api_key: str = ""
    claude_model: str = "claude-sonnet-4-5"

    # --- Web search ---
    tavily_api_key: str = ""

    # --- File upload ---
    max_upload_size_mb: int = 20
    allowed_file_types: list[str] = ["application/pdf", "image/png", "image/jpeg", "image/webp"]


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings singleton."""
    return Settings()
