# Phase plan

Each phase is a branch, a PR into `main`, and an owner approval before the next phase starts.

| Phase | Branch | Goal | Exit criteria |
|---|---|---|---|
| 0 | `phase-0-docs` | Docs, ADRs, design tokens, brain and API contracts | Docs reviewed and approved |
| 1 | `phase-1-skeleton` | Monorepo, Docker Compose (Postgres+pgvector, Redis, Ollama, Langfuse), FastAPI health endpoints, config validation, Alembic, Next.js + Tailwind + shadcn + tokens, CI green | `docker compose up` works first time; CI green |
| 2 | `phase-2-chat` | LiteLLM router with failover, SSE end to end, persistence, auth, rate limiting, chat UI with streaming | Failover tests pass with simulated 429 and 5xx; streaming works in the browser |
| 3 | `phase-3-brain` | LangGraph nodes, four memory types, ranking, reflection worker, persona and modes, memories screen | Retrieval eval recall@5 at least 0.9; memory edit, delete and export work |
| 4 | `phase-4-voice` | Web Speech STT, VAD, barge-in, server STT fallback, streaming TTS, audio hooks, captions | Barge-in stops playback within 300ms; captions present |
| 5 | `phase-5-living-ui` | R3F orb with five states and emotion tint, aura, GSAP onboarding, command palette, sounds, haptics, 2D fallback, reduced motion | Lighthouse 95+; 60fps target on a mid-range device; reduced-motion checks pass |
| 6 | `phase-6-tools` | Web search, weather, URL reader, notes, reminders and check-ins, tool step chips | Each tool has schema, timeout, tests and allow-list entry |
| 7 | `phase-7-launch` | Guardrails, Presidio, evals in CI, Playwright E2E, Lighthouse, dashboards, security review, free-tier deploy, demo GIF | Deploy live; all checklist items in the master plan pass |

## Open decisions (ask before the relevant phase)

1. Auth provider: Supabase Auth (recommended) or Auth.js. Needed before Phase 2. See ADR 0005.
2. Voice per mode: one default voice, or a voice per mode. Needed before Phase 4.
3. Memory retention default: keep forever (recommended) or expire. Needed before Phase 3.
