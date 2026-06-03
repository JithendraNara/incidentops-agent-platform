"""Application configuration loaded from environment variables."""
from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Centralized settings for the IncidentOps backend.

    All values can be overridden via environment variables. The .env file
    is loaded automatically if present in the working directory.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # App
    app_name: str = "IncidentOps"
    app_env: Literal["dev", "staging", "prod", "test"] = "dev"
    log_level: str = "INFO"

    # Database
    database_url: str = Field(
        default="sqlite+aiosqlite:///./incidentops.db",
        description="Async SQLAlchemy URL. Use postgresql+asyncpg://... in prod.",
    )

    # LLM providers
    openai_api_key: str | None = None
    anthropic_api_key: str | None = None
    default_llm_provider: Literal["openai", "anthropic"] = "openai"
    default_llm_model: str = "gpt-4o-mini"

    # Pinecone
    pinecone_api_key: str | None = None
    pinecone_index: str = "incidentops-runbooks"
    pinecone_environment: str = "us-east-1"
    embedding_model: str = "text-embedding-3-small"

    # Redis (for cache + batcher)
    redis_url: str | None = None  # Falls back to in-process cache if unset

    # Observability
    otel_exporter_otlp_endpoint: str | None = None
    enable_metrics: bool = True

    # Agent behavior
    max_agent_iterations: int = 8
    require_human_approval_for_actions: bool = True
    agent_temperature: float = 0.2

    # Evaluation
    eval_benchmark_path: str = "data/eval_benchmarks.jsonl"
    eval_passing_score: float = 0.75


@lru_cache
def get_settings() -> Settings:
    return Settings()
