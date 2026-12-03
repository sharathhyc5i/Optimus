import pytest
from app.core.config import Settings
from pydantic import ValidationError


def test_cors_origins_parsed_from_csv() -> None:
    s = Settings(cors_allowed_origins="http://a.test, http://b.test", _env_file=None)  # type: ignore[call-arg]
    assert s.cors_allowed_origins == ["http://a.test", "http://b.test"]


def test_production_rejects_default_secret() -> None:
    with pytest.raises(ValidationError, match="AUTH_SECRET"):
        Settings(app_env="production", auth_dev_session_enabled=False, _env_file=None)  # type: ignore[call-arg]


def test_production_rejects_dev_session() -> None:
    with pytest.raises(ValidationError, match="AUTH_DEV_SESSION_ENABLED"):
        Settings(
            app_env="production",
            auth_secret="x" * 40,
            auth_dev_session_enabled=True,
            _env_file=None,  # type: ignore[call-arg]
        )


def test_production_accepts_safe_config() -> None:
    s = Settings(
        app_env="production",
        auth_secret="x" * 40,
        auth_dev_session_enabled=False,
        cors_allowed_origins="https://optimus.example",
        _env_file=None,  # type: ignore[call-arg]
    )
    assert s.app_env == "production"


def test_list_settings_parse_from_real_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    # Regression: pydantic-settings must not JSON-decode comma-separated env values.
    monkeypatch.setenv("CORS_ALLOWED_ORIGINS", "http://a.test,http://b.test")
    monkeypatch.setenv("LLM_PROVIDER_ORDER", "Groq, ollama")
    s = Settings(_env_file=None)  # type: ignore[call-arg]
    assert s.cors_allowed_origins == ["http://a.test", "http://b.test"]
    assert s.llm_provider_order == ["groq", "ollama"]


def test_unknown_provider_rejected() -> None:
    with pytest.raises(ValidationError, match="Unknown LLM providers"):
        Settings(llm_provider_order="groq,made-up", _env_file=None)  # type: ignore[call-arg]
