"""Test doubles for LLM calls. No network, no provider keys needed."""

from __future__ import annotations

from collections.abc import AsyncIterator, Sequence
from types import SimpleNamespace
from typing import Any

from app.services.llm_router import (
    AllProvidersFailedError,
    ChatMessage,
    LLMToken,
    StreamInterruptedError,
)


class ProviderHTTPError(Exception):
    """Mimics a LiteLLM exception: carries the HTTP status on ``status_code``."""

    def __init__(self, status_code: int) -> None:
        super().__init__(f"provider returned {status_code}")
        self.status_code = status_code


class ScriptedLLM:
    """Implements the LLMClient protocol with a fixed script per instance."""

    def __init__(
        self,
        tokens: Sequence[str] = ("Hello", " there"),
        *,
        provider: str = "groq",
        fail_before: bool = False,
        fail_mid_stream: bool = False,
    ) -> None:
        self.tokens = list(tokens)
        self.provider = provider
        self.fail_before = fail_before
        self.fail_mid_stream = fail_mid_stream
        self.calls: list[list[ChatMessage]] = []

    async def stream(self, messages: list[ChatMessage]) -> AsyncIterator[LLMToken]:
        self.calls.append(messages)
        if self.fail_before:
            raise AllProvidersFailedError("scripted failure")
        for index, text in enumerate(self.tokens):
            if self.fail_mid_stream and index == 1:
                raise StreamInterruptedError(self.provider)
            yield LLMToken(text=text, provider=self.provider)


def _chunk(content: str) -> Any:
    return SimpleNamespace(choices=[SimpleNamespace(delta=SimpleNamespace(content=content))])


async def _chunks(tokens: Sequence[str], then_raise: BaseException | None) -> AsyncIterator[Any]:
    for token in tokens:
        yield _chunk(token)
    if then_raise is not None:
        raise then_raise


class FakeCompletion:
    """Stands in for ``litellm.acompletion``.

    ``outcomes`` maps a LiteLLM model string to one of:
    - a list of tokens: streams them successfully
    - an exception instance: raised before any token
    - ``("partial", tokens, exc)``: streams tokens then raises ``exc``
    """

    def __init__(self, outcomes: dict[str, Any]) -> None:
        self.outcomes = outcomes
        self.calls: list[str] = []

    async def __call__(self, **kwargs: Any) -> AsyncIterator[Any]:
        model = str(kwargs["model"])
        self.calls.append(model)
        outcome = self.outcomes[model]
        if isinstance(outcome, BaseException):
            raise outcome
        if isinstance(outcome, tuple) and outcome and outcome[0] == "partial":
            _, tokens, exc = outcome
            return _chunks(tokens, exc)
        return _chunks(outcome, None)


REFLECTION_PROMPT_START = "You extract durable memories"


def reply_calls(calls: list[list[ChatMessage]]) -> list[list[ChatMessage]]:
    """Drop the reflection (extraction) calls so tests can assert on the reply calls only."""
    return [call for call in calls if not call[0].content.startswith(REFLECTION_PROMPT_START)]
