"""Single entry point for every LLM call, with ordered failover.

Rules (see docs/FREE_TIER_LIMITS.md):
- A 429 or 5xx or connection error moves to the next provider and puts the failed provider
  into cooldown (Redis, ``LLM_COOLDOWN_SECONDS``).
- Other 4xx responses are configuration errors: log them, skip the provider, no cooldown.
- A failure before the first token fails over. A failure after tokens have streamed cannot
  be replayed without duplicating text, so it is reported as an interrupted stream.
- Model IDs, keys and base URLs come only from settings.
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from typing import Any, Protocol

from app.core.config import Settings
from redis.asyncio import Redis

logger = logging.getLogger("app.llm")

Completion = Callable[..., Awaitable[AsyncIterator[Any]]]
COOLDOWN_PREFIX = "llm:cooldown:"


class LLMError(Exception):
    """Base class for router failures."""


class AllProvidersFailedError(LLMError):
    """Every configured provider failed or is cooling down, before any token was produced."""


class StreamInterruptedError(LLMError):
    """The provider failed after some tokens were already streamed to the user."""


@dataclass(frozen=True)
class ChatMessage:
    role: str
    content: str


@dataclass(frozen=True)
class ProviderSpec:
    name: str
    model: str  # LiteLLM model string, e.g. "groq/<model id from config>"
    api_key: str | None
    api_base: str | None


@dataclass(frozen=True)
class LLMToken:
    text: str
    provider: str


class LLMClient(Protocol):
    def stream(self, messages: list[ChatMessage]) -> AsyncIterator[LLMToken]: ...


def build_providers(settings: Settings) -> list[ProviderSpec]:
    """Providers in configured order. A provider is included only if it has what it needs."""
    specs: list[ProviderSpec] = []
    for name in settings.llm_provider_order:
        if name == "ollama":
            if settings.ollama_model:
                specs.append(
                    ProviderSpec(
                        "ollama",
                        f"ollama_chat/{settings.ollama_model}",
                        None,
                        settings.ollama_base_url,
                    )
                )
            continue
        key, model = _key_and_model(settings, name)
        if key and model:
            specs.append(ProviderSpec(name, f"{name}/{model}", key, None))
    return specs


def _key_and_model(settings: Settings, name: str) -> tuple[str | None, str | None]:
    pairs: dict[str, tuple[Any, str | None]] = {
        "groq": (settings.groq_api_key, settings.groq_model),
        "gemini": (settings.gemini_api_key, settings.gemini_model),
        "openrouter": (settings.openrouter_api_key, settings.openrouter_model),
        "cerebras": (settings.cerebras_api_key, settings.cerebras_model),
    }
    secret, model = pairs[name]
    return (secret.get_secret_value() if secret else None), model


def _status_code(exc: BaseException) -> int | None:
    value = getattr(exc, "status_code", None)
    return value if isinstance(value, int) else None


def _is_retryable(exc: BaseException) -> bool:
    status = _status_code(exc)
    if status is None:
        return True  # connection, timeout, or unknown transport failure
    return status == 429 or status >= 500


def _delta_text(chunk: Any) -> str:
    try:
        content = chunk.choices[0].delta.content
    except (AttributeError, IndexError, TypeError):
        return ""
    return content if isinstance(content, str) else ""


class LiteLLMRouter:
    def __init__(
        self,
        settings: Settings,
        redis: Redis,
        completion: Completion | None = None,
    ) -> None:
        self._settings = settings
        self._redis = redis
        self._providers = build_providers(settings)
        if completion is None:
            import litellm

            litellm.suppress_debug_info = True
            completion = litellm.acompletion
        self._completion = completion

    @property
    def providers(self) -> list[ProviderSpec]:
        return list(self._providers)

    async def _cooling_down(self, name: str) -> bool:
        return bool(await self._redis.exists(f"{COOLDOWN_PREFIX}{name}"))

    async def _start_cooldown(self, name: str) -> None:
        ttl = self._settings.llm_cooldown_seconds
        if ttl > 0:
            await self._redis.set(f"{COOLDOWN_PREFIX}{name}", "1", ex=ttl)

    async def stream(self, messages: list[ChatMessage]) -> AsyncIterator[LLMToken]:
        if not self._providers:
            raise AllProvidersFailedError("no LLM provider is configured")
        payload = [{"role": m.role, "content": m.content} for m in messages]
        for spec in self._providers:
            if await self._cooling_down(spec.name):
                logger.info("llm_skip_cooldown", extra={"provider": spec.name})
                continue
            produced = False
            try:
                response = await self._completion(
                    model=spec.model,
                    messages=payload,
                    stream=True,
                    api_key=spec.api_key,
                    api_base=spec.api_base,
                    timeout=self._settings.llm_request_timeout_seconds,
                    max_tokens=self._settings.llm_max_output_tokens,
                    num_retries=0,
                )
                async for chunk in response:
                    text = _delta_text(chunk)
                    if text:
                        produced = True
                        yield LLMToken(text=text, provider=spec.name)
                logger.info("llm_completed", extra={"provider": spec.name})
                return
            except LLMError:
                raise
            except Exception as exc:
                status = _status_code(exc)
                if produced:
                    logger.warning(
                        "llm_stream_interrupted",
                        extra={"provider": spec.name, "status": status},
                    )
                    raise StreamInterruptedError(spec.name) from exc
                if _is_retryable(exc):
                    await self._start_cooldown(spec.name)
                    logger.warning(
                        "llm_failover",
                        extra={
                            "provider": spec.name,
                            "status": status,
                            "error": type(exc).__name__,
                        },
                    )
                    continue
                logger.error(
                    "llm_configuration_error",
                    extra={"provider": spec.name, "status": status, "error": type(exc).__name__},
                )
                continue
        raise AllProvidersFailedError("all LLM providers failed or are cooling down")
