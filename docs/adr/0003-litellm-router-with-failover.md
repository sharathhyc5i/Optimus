# ADR 0003: LiteLLM as the LLM router, with ordered failover

- **Status:** accepted
- **Date:** Phase 0

## Context

Free-tier providers have strict and changing rate limits. Optimus must keep answering when one provider returns 429 or 5xx. Providers also differ in API shape, and their model IDs change often.

## Decision

Route every LLM call through `services/llm_router.py`, which uses **LiteLLM** (open source, MIT) for an OpenAI-compatible interface across providers. The router applies an ordered failover chain set by `LLM_PROVIDER_ORDER`:

1. Groq
2. Google AI Studio (Gemini)
3. OpenRouter `:free` models
4. Ollama (local)

Rules: retry once on network and 5xx errors; move on immediately on 429; cool a provider down for `LLM_COOLDOWN_SECONDS`; never retry 4xx other than 429. All model IDs come from config.

## Alternatives considered

- **Hand-rolled provider adapters.** Full control, but duplicates work LiteLLM already does and makes streaming parity harder.
- **OpenRouter only.** One key, but shared capacity on `:free` models means more queueing and less control.
- **LangChain chat models.** Possible, but the brain already uses LangGraph; a second abstraction layer adds complexity.

## Consequences

- Adding a provider means adding config and, if needed, a LiteLLM mapping. No change to the brain.
- The failover chain is testable: a fake provider returns 429 and 503 in CI.
- Langfuse traces every call, with the provider that answered recorded for the UI.
- LiteLLM's API evolves. Pin the version and re-run the failover tests on every upgrade.
