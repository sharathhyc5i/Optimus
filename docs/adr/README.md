# Architecture Decision Records

| # | Decision | Status |
|---|---|---|
| [0001](0001-use-langgraph.md) | Use LangGraph for the agent brain | accepted |
| [0002](0002-pgvector-over-qdrant.md) | pgvector over a dedicated vector database | accepted |
| [0003](0003-litellm-router-with-failover.md) | LiteLLM as the LLM router, with ordered failover | accepted |
| [0004](0004-kokoro-tts-with-piper-fallback.md) | Kokoro-82M for TTS, Piper as CPU fallback | accepted |
| [0005](0005-supabase-auth-and-database.md) | Supabase for auth and hosted Postgres | accepted, owner confirmation pending |
| [0006](0006-row-level-security-for-user-isolation.md) | Row-level security for per-user data isolation | accepted |
| [0007](0007-embeddings-384-dimensions.md) | 384-dimensional embeddings with a free local default | accepted |

New ADR: copy the format of an existing one, number it with the next free number, and add it to this table in the same PR.
