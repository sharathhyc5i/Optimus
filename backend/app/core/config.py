"""Typed, validated application settings.

Every value comes from the environment (or the repo-level ``.env``). Nothing
here hardcodes a model ID, key or URL that should be configurable. Validation
runs once at import of ``get_settings`` so a misconfigured process fails fast.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Annotated, Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=("../.env", ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # ---- App -------------------------------------------------------------
    app_env: Literal["development", "staging", "production", "test"] = "development"
    app_name: str = "Optimus"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    public_app_url: str = "http://localhost:3000"
    cors_allowed_origins: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:3000"]
    )
    request_body_max_bytes: int = Field(default=65_536, ge=1024)

    # ---- Database ----------------------------------------------------------
    database_url: str = "postgresql+asyncpg://optimus:optimus@localhost:5432/optimus"
    database_pool_size: int = Field(default=5, ge=1, le=50)

    # ---- Redis -------------------------------------------------------------
    redis_url: str = "redis://localhost:6379/0"

    # ---- Auth ----------------------------------------------------------------
    auth_provider: Literal["supabase", "authjs"] = "supabase"
    auth_secret: SecretStr = SecretStr("dev-only-secret-change-me-0123456789abcdef")
    auth_jwt_audience: str = "authenticated"
    auth_dev_session_enabled: bool = True

    # ---- Rate limits -----------------------------------------------------------
    rate_limit_per_user_per_minute: int = Field(default=20, ge=1)
    rate_limit_per_ip_per_minute: int = Field(default=60, ge=1)

    # ---- LLM router -----------------------------------------------------------
    # Ordered failover chain. Providers without a key (or without a model ID) are skipped.
    llm_provider_order: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["groq", "gemini", "openrouter", "ollama"]
    )
    llm_request_timeout_seconds: float = Field(default=30.0, gt=0)
    llm_cooldown_seconds: int = Field(default=60, ge=0)
    llm_max_output_tokens: int = Field(default=700, ge=16)
    groq_api_key: SecretStr | None = None
    groq_model: str | None = None
    gemini_api_key: SecretStr | None = None
    gemini_model: str | None = None
    openrouter_api_key: SecretStr | None = None
    openrouter_model: str | None = None
    cerebras_api_key: SecretStr | None = None
    cerebras_model: str | None = None
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str | None = None

    # ---- Chat --------------------------------------------------------------------
    chat_history_turns: int = Field(default=12, ge=1, le=50)
    chat_max_message_chars: int = Field(default=8_000, ge=1)
    default_mode: Literal["friend", "colleague", "assistant"] = "friend"

    # ---- Brain: embeddings and memory -------------------------------------------
    embedding_provider: Literal["hashing", "ollama"] = "hashing"
    embedding_model: str = "nomic-embed-text"
    embedding_dimensions: int = Field(default=384, ge=8, le=4096)
    memory_top_k: int = Field(default=5, ge=1, le=20)
    memory_procedural_limit: int = Field(default=5, ge=0, le=20)
    memory_weight_similarity: float = Field(default=0.6, ge=0)
    memory_weight_recency: float = Field(default=0.2, ge=0)
    memory_weight_importance: float = Field(default=0.2, ge=0)
    memory_recency_decay_per_hour: float = Field(default=0.995, gt=0, le=1)
    memory_episodic_decay_per_hour: float = Field(default=0.999, gt=0, le=1)
    memory_dedupe_threshold: float = Field(default=0.92, gt=0, le=1)
    memory_conflict_threshold: float = Field(default=0.75, gt=0, le=1)
    episode_idle_minutes: int = Field(default=30, ge=5)
    # "arq" sends reflection to the worker process; "inline" runs it in-process (tests, demos).
    reflection_mode: Literal["arq", "inline"] = "arq"

    # ---- Observability -----------------------------------------------------------
    metrics_token: SecretStr | None = None
    sentry_dsn: str | None = None

    @model_validator(mode="after")
    def _check_embedding_dimensions(self) -> Settings:
        # The vector column is created by migration 0003 with this size. Changing it needs a new
        # migration and a re-embed job (see ADR 0007).
        if self.embedding_dimensions != 384:
            raise ValueError("EMBEDDING_DIMENSIONS must be 384 in this release (see ADR 0007)")
        if (
            self.memory_weight_similarity
            + self.memory_weight_recency
            + self.memory_weight_importance
            <= 0
        ):
            raise ValueError("memory ranking weights must not all be zero")
        return self

    @field_validator("llm_provider_order", mode="before")
    @classmethod
    def _split_providers(cls, value: object) -> object:
        if isinstance(value, str):
            return [item.strip().lower() for item in value.split(",") if item.strip()]
        return value

    @field_validator("llm_provider_order")
    @classmethod
    def _known_providers(cls, value: list[str]) -> list[str]:
        known = {"groq", "gemini", "openrouter", "cerebras", "ollama"}
        unknown = sorted(set(value) - known)
        if unknown:
            raise ValueError(f"Unknown LLM providers: {unknown}")
        if not value:
            raise ValueError("LLM_PROVIDER_ORDER must list at least one provider")
        return value

    @field_validator("cors_allowed_origins", mode="before")
    @classmethod
    def _split_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @model_validator(mode="after")
    def _check_production_safety(self) -> Settings:
        if self.app_env == "production":
            if self.auth_secret.get_secret_value().startswith("dev-only"):
                raise ValueError("AUTH_SECRET must be set to a real value in production")
            if self.auth_dev_session_enabled:
                raise ValueError("AUTH_DEV_SESSION_ENABLED must be false in production")
            if "*" in self.cors_allowed_origins:
                raise ValueError("CORS wildcard is not allowed in production")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
