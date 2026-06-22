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

    # --- LangSmith observability ---
    # Set LANGCHAIN_TRACING_V2=true and LANGSMITH_API_KEY to enable tracing.
    langsmith_api_key: str = ""
    langsmith_project: str = "portfolio-advisor"
    # LANGCHAIN_TRACING_V2 is read directly by the LangChain runtime from the
    # environment; we expose it here only for documentation / .env generation.
    langchain_tracing_v2: bool = False
    langchain_endpoint: str = "https://api.smith.langchain.com"

    # --- Rate limiting ---
    # Maximum requests per minute allowed per external API client.
    anthropic_rate_limit_rpm: int = 50
    tavily_rate_limit_rpm: int = 100

    # --- File upload ---
    max_upload_size_mb: int = 20
    allowed_file_types: list[str] = ["application/pdf", "image/png", "image/jpeg", "image/webp"]


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings singleton."""
    return Settings()
