import pytest
from app.core.config import Settings
from app.services.llm_router import (
    AllProvidersFailedError,
    ChatMessage,
    LiteLLMRouter,
    StreamInterruptedError,
    build_providers,
)
from redis.asyncio import Redis
from tests.conftest import TEST_REDIS_URL
from tests.fakes import FakeCompletion, ProviderHTTPError

MSG = [ChatMessage(role="user", content="hi")]


def _settings(order: str = "groq,gemini,openrouter", **extra: object) -> Settings:
    return Settings(
        llm_provider_order=order,
        groq_api_key="gk",
        groq_model="model-a",
        gemini_api_key="gemk",
        gemini_model="model-b",
        openrouter_api_key="ork",
        openrouter_model="model-c",
        llm_cooldown_seconds=60,
        _env_file=None,  # type: ignore[call-arg]
        **extra,
    )


@pytest.fixture
async def redis() -> Redis:
    client = Redis.from_url(TEST_REDIS_URL, decode_responses=True)
    await client.flushdb()
    yield client
    await client.aclose()


async def _collect(router: LiteLLMRouter) -> tuple[str, str]:
    text, provider = "", ""
    async for token in router.stream(MSG):
        text += token.text
        provider = token.provider
    return text, provider


def test_providers_come_from_config_only() -> None:
    specs = build_providers(_settings())
    assert [s.model for s in specs] == ["groq/model-a", "gemini/model-b", "openrouter/model-c"]


def test_provider_without_key_is_skipped() -> None:
    s = Settings(llm_provider_order="groq,gemini", groq_api_key="k", groq_model="m", _env_file=None)  # type: ignore[call-arg]
    assert [p.name for p in build_providers(s)] == ["groq"]


def test_ollama_needs_only_a_model_and_base_url() -> None:
    s = Settings(
        llm_provider_order="ollama",
        ollama_model="llama-local",
        _env_file=None,  # type: ignore[call-arg]
    )
    spec = build_providers(s)[0]
    assert spec.model == "ollama_chat/llama-local"
    assert spec.api_base == "http://localhost:11434"


async def test_uses_first_healthy_provider(redis: Redis) -> None:
    fake = FakeCompletion({"groq/model-a": ["ok", "!"]})
    router = LiteLLMRouter(_settings(), redis, completion=fake)
    assert await _collect(router) == ("ok!", "groq")
    assert fake.calls == ["groq/model-a"]


@pytest.mark.parametrize("status", [429, 500, 503])
async def test_fails_over_on_rate_limit_and_server_errors(redis: Redis, status: int) -> None:
    fake = FakeCompletion(
        {"groq/model-a": ProviderHTTPError(status), "gemini/model-b": ["from gemini"]}
    )
    router = LiteLLMRouter(_settings(), redis, completion=fake)
    assert await _collect(router) == ("from gemini", "gemini")
    assert fake.calls == ["groq/model-a", "gemini/model-b"]


async def test_failed_provider_enters_cooldown(redis: Redis) -> None:
    fake = FakeCompletion({"groq/model-a": ProviderHTTPError(429), "gemini/model-b": ["g"]})
    router = LiteLLMRouter(_settings(), redis, completion=fake)
    await _collect(router)
    assert await redis.exists("llm:cooldown:groq") == 1
    # Second request skips groq entirely while it is cooling down.
    fake.calls.clear()
    await _collect(router)
    assert fake.calls == ["gemini/model-b"]


async def test_bad_request_skips_without_cooldown(redis: Redis) -> None:
    fake = FakeCompletion({"groq/model-a": ProviderHTTPError(400), "gemini/model-b": ["g"]})
    router = LiteLLMRouter(_settings(), redis, completion=fake)
    assert await _collect(router) == ("g", "gemini")
    assert await redis.exists("llm:cooldown:groq") == 0


async def test_all_providers_failing_raises(redis: Redis) -> None:
    fake = FakeCompletion(
        {
            "groq/model-a": ProviderHTTPError(503),
            "gemini/model-b": ProviderHTTPError(429),
            "openrouter/model-c": ConnectionError("network down"),
        }
    )
    router = LiteLLMRouter(_settings(), redis, completion=fake)
    with pytest.raises(AllProvidersFailedError):
        await _collect(router)


async def test_no_configured_provider_is_an_error(redis: Redis) -> None:
    router = LiteLLMRouter(
        Settings(llm_provider_order="groq", _env_file=None),  # type: ignore[call-arg]
        redis,
        completion=FakeCompletion({}),
    )
    with pytest.raises(AllProvidersFailedError):
        await _collect(router)


async def test_failure_after_tokens_is_not_replayed(redis: Redis) -> None:
    fake = FakeCompletion(
        {
            "groq/model-a": ("partial", ["half "], ProviderHTTPError(503)),
            "gemini/model-b": ["never used"],
        }
    )
    router = LiteLLMRouter(_settings(), redis, completion=fake)
    with pytest.raises(StreamInterruptedError):
        await _collect(router)
    assert fake.calls == ["groq/model-a"]


def test_default_completion_is_litellm_and_constructs() -> None:
    # Guards the real import path: the router must build with LiteLLM when no fake is injected.
    import litellm

    router = LiteLLMRouter(
        Settings(llm_provider_order="ollama", ollama_model="m", _env_file=None),  # type: ignore[call-arg]
        Redis.from_url(TEST_REDIS_URL),
    )
    assert router._completion is litellm.acompletion
