"""Shared test fixtures. Tests use the real local Postgres and Redis from docker compose
(or the same services installed natively). Set TEST_DATABASE_URL / TEST_REDIS_URL to override."""

from __future__ import annotations

import os
import subprocess
import sys
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
import redis as redis_sync
from app.core.config import Settings
from app.main import create_app
from fastapi.testclient import TestClient

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+asyncpg://optimus:optimus@localhost:5432/optimus_test"
)
TEST_REDIS_URL = os.environ.get("TEST_REDIS_URL", "redis://localhost:6379/15")


BACKEND_DIR = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session", autouse=True)
def _migrated_database() -> None:
    """Apply Alembic migrations to the test database once per test session."""
    env = {**os.environ, "DATABASE_URL": TEST_DATABASE_URL}
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=BACKEND_DIR,
        env=env,
        check=True,
        capture_output=True,
    )


@pytest.fixture(autouse=True)
def _clean_redis() -> Iterator[None]:
    # Rate-limit counters and LLM cooldowns must not leak between tests.
    redis_sync.Redis.from_url(TEST_REDIS_URL).flushdb()
    yield


@pytest.fixture
def settings() -> Settings:
    return Settings(
        app_env="test",
        log_level="WARNING",
        database_url=TEST_DATABASE_URL,
        redis_url=TEST_REDIS_URL,
        metrics_token="test-metrics-token",
        cors_allowed_origins=["http://localhost:3000"],
        rate_limit_per_ip_per_minute=10_000,
        rate_limit_per_user_per_minute=20,
        llm_provider_order="groq",
        reflection_mode="inline",
        _env_file=None,  # type: ignore[call-arg]
    )


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    app = create_app(settings)
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def make_client(settings: Settings) -> Iterator[Callable[..., TestClient]]:
    """Build a client with a chosen settings override and an injected LLM client."""
    opened: list[TestClient] = []

    def _make(llm: Any = None, **overrides: Any) -> TestClient:
        cfg = settings.model_copy(update=overrides)
        test_client = TestClient(create_app(cfg, llm=llm))
        test_client.__enter__()
        opened.append(test_client)
        return test_client

    yield _make
    for test_client in opened:
        test_client.__exit__(None, None, None)


def auth_header(client: TestClient) -> dict[str, str]:
    token = client.post("/api/v1/auth/dev-session").json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
