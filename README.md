# Optimus

> A virtual AI companion with a real brain: it remembers you, talks with you by voice or text, and lives in a shader orb.

<!-- TODO for Phase 7: replace with the hero GIF of the orb (docs/assets/orb-hero.gif). -->
*Hero GIF of the orb: coming in Phase 7.*

Optimus is a web-based (installable PWA) AI companion that switches between three relationship modes:

| Mode | Personality |
|---|---|
| **Friend** | Warm, casual, emotionally aware. Remembers how your week went. |
| **Colleague** | Sharp, technical, honest pushback. Reviews code, challenges weak ideas. |
| **Assistant** | Efficient, proactive, organised. Reminders, summaries, planning, web search. |

## Features (target state)

- **Long-term memory:** episodic, semantic and procedural memories in Postgres + pgvector, ranked by similarity, recency and importance.
- **Consistent persona:** one character with per-mode overlays. It never claims to be human.
- **Emotional awareness:** detects mood and adapts tone; the orb tints with the conversation.
- **Proactive follow-ups:** check-ins such as "ask how the interview went on Friday".
- **Tools:** web search, weather, URL reader, notes, reminders, calculator, calendar `.ics` export.
- **Voice:** browser speech recognition, in-browser voice activity detection with barge-in, streamed text-to-speech.
- **Living UI:** a 3D shader orb with five states, an aura that reacts to audio, GSAP onboarding, a command palette (⌘K).
- **Privacy first:** a "What Optimus remembers about me" screen to view, edit, pin, delete, export or wipe memories.
- **Free-first:** every component runs on free tiers or open source, and each provider is swappable through config.

## Architecture

```mermaid
flowchart LR
  U[User: voice or text] --> W[Next.js PWA]
  W -- SSE / WS --> A[FastAPI]
  A --> B[LangGraph brain]
  B --> R[LiteLLM router]
  R --> P1[Groq] --> P2[Gemini] --> P3[OpenRouter :free] --> P4[Ollama local]
  B --> M[(Postgres + pgvector)]
  B --> C[(Redis)]
  A --> Q[ARQ workers]
```

See [ARCHITECTURE.md](ARCHITECTURE.md) for the full diagrams and [docs/BRAIN.md](docs/BRAIN.md) for the cognitive design.

## Tech stack

![Next.js](https://img.shields.io/badge/Next.js-App%20Router-black) ![React](https://img.shields.io/badge/React-19-61dafb) ![TypeScript](https://img.shields.io/badge/TypeScript-strict-3178c6) ![FastAPI](https://img.shields.io/badge/FastAPI-async-009688) ![LangGraph](https://img.shields.io/badge/LangGraph-agent%20graph-7c3aed) ![Postgres](https://img.shields.io/badge/Postgres-pgvector-336791) ![Redis](https://img.shields.io/badge/Redis-cache%20%26%20queue-dc382d) ![License](https://img.shields.io/badge/license-MIT-green)

Frontend: Next.js, React, TypeScript, Tailwind + shadcn/ui, Motion, GSAP, React Three Fiber, Zustand, TanStack Query, Silero VAD.
Backend: Python 3.12, FastAPI, Pydantic v2, LangGraph, LiteLLM, SQLAlchemy 2.0 (async), Alembic, ARQ.

## Run locally in 3 commands

```bash
git clone https://github.com/sharathhy/OptimusAssitant.git && cd OptimusAssitant
cp .env.example .env
docker compose up
```

> These commands work from Phase 1 onwards. Phase 0 is docs only.

## Environment variables

Every variable is listed with comments in [`.env.example`](.env.example). Summary:

| Variable | Required | Purpose |
|---|---|---|
| `DATABASE_URL` | yes | Postgres + pgvector connection string |
| `REDIS_URL` | yes | Redis for cache, rate limits and jobs |
| `LLM_PROVIDER_ORDER` | yes | Failover order, e.g. `groq,gemini,openrouter,ollama` |
| `GROQ_API_KEY`, `GEMINI_API_KEY`, `OPENROUTER_API_KEY` | at least one | Free-tier provider keys |
| `GROQ_MODEL`, `GEMINI_MODEL`, `OPENROUTER_MODEL`, `OLLAMA_MODEL` | yes | Model IDs (never hardcoded) |
| `AUTH_SECRET`, `AUTH_*` | yes | Auth provider settings |
| `SENTRY_DSN`, `LANGFUSE_*` | no | Error tracking and LLM traces |
| `FEATURE_REALTIME_VOICE` | no | Enables the full-duplex voice pipeline (default off) |

## Free-tier deployment

Step-by-step guide: [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) (frontend on Vercel, backend on Render / Koyeb / Fly.io, database on Supabase or Neon, Redis on Upstash).
Provider limits and failover order: [docs/FREE_TIER_LIMITS.md](docs/FREE_TIER_LIMITS.md).

## Screenshots

Screenshots of the Friend, Colleague and Assistant modes will be added in Phase 5 (living UI).

## Memory privacy

Your memories belong to you.

- Open **Memories** to see everything Optimus has stored about you, with its source conversation and confidence.
- Edit, pin or delete any memory. Deleted memories are removed from search immediately.
- Export everything as JSON (`GET /api/v1/memories/export`), or wipe it all.
- Set a data-retention period in **Settings**.
- Optimus is an AI and says so. It is not a substitute for professional care, and it encourages real-world relationships.

## Testing and evals

- **Backend:** pytest (unit and API, LLM mocked), memory-retrieval eval set.
- **Frontend:** Vitest + React Testing Library; Playwright E2E for onboarding, chat, mocked voice and memory edit/delete.
- **LLM evals:** a golden set of 30 conversations checking persona consistency, memory recall and refusal behaviour, run in CI (`uv run pytest tests/evals -m evals`).

Details: [CONTRIBUTING.md](CONTRIBUTING.md).

## Roadmap

- [x] Phase 0: docs, design system, brain design, ADRs
- [ ] Phase 1: skeleton and infrastructure (monorepo, Docker Compose, CI)
- [ ] Phase 2: core chat, LLM router with failover, SSE streaming, auth
- [ ] Phase 3: the brain (LangGraph, four memory types, reflection, memories screen)
- [ ] Phase 4: voice (STT, VAD, barge-in, streaming TTS)
- [ ] Phase 5: living UI (3D orb, aura, onboarding, command palette)
- [ ] Phase 6: tools and proactivity (search, weather, reminders, check-ins)
- [ ] Phase 7: hardening and launch (guardrails, evals in CI, E2E, deploy)

## Security

See [SECURITY.md](SECURITY.md) to report a vulnerability.

## License

MIT, see [LICENSE](LICENSE). © Sharath (GitHub: [sharathhy](https://github.com/sharathhy)).
