"""Typed, validated application settings.

Every value comes from the environment (or the repo-level ``.env``). Nothing
here hardcodes a model ID, key or URL that should be configurable. Validation
runs once at import of ``get_settings`` so a misconfigured process fails fast.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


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
    cors_allowed_origins: list[str] = Field(default_factory=lambda: ["http://localhost:3000"])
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

    # ---- Observability -----------------------------------------------------------
    metrics_token: SecretStr | None = None
    sentry_dsn: str | None = None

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
