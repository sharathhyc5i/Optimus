# CLAUDE.md: Project memory for AI coding agents

## Project
Optimus (repo: github.com/sharathhyc5i/Optimus): a production-ready AI companion (Friend / Colleague / Assistant modes) with long-term memory, voice, and a living animated UI. Free-first stack.

## Commands
- Dev (all):        docker compose up   (db, redis, api, web; add `--profile local-llm` for Ollama)
- Frontend:         cd frontend && pnpm dev | pnpm test | pnpm lint | pnpm typecheck | pnpm build | pnpm e2e
- Backend:          cd backend && uv run uvicorn app.main:create_app --factory --reload | uv run pytest | uv run ruff check . | uv run mypy app
- Migrations:       cd backend && uv run alembic revision -m "msg" && uv run alembic upgrade head
- Evals:            cd backend && uv run pytest -m evals   (needs live provider keys; not run in plain CI)
- Tests need local Postgres (pgvector) and Redis: `docker compose up -d db redis`, or set TEST_DATABASE_URL / TEST_REDIS_URL.

## Architecture (short)
Next.js (App Router) -> SSE/WS -> FastAPI -> LangGraph brain -> LiteLLM router (Groq -> Gemini -> OpenRouter -> Ollama)
Memory: Postgres+pgvector (episodic/semantic/procedural) + Redis (working memory, rate limits, queue)
See ARCHITECTURE.md and docs/BRAIN.md.

## Conventions
- TypeScript strict; no `any`. Python fully typed; Pydantic v2 for all I/O.
- Never hardcode model IDs/keys/URLs: use settings (backend/app/core/config.py, frontend/lib/env.ts).
- Every LLM call goes through services/llm_router.py (never call providers directly).
- Every tool: Pydantic schema + timeout + tests + allow-list entry.
- Animations: use tokens from docs/DESIGN_SYSTEM.md; wrap with useMotionPreference().
- Components: shadcn/ui primitives in components/ui; feature components by domain folder.
- Git: branch per phase/feature off `main`, Conventional Commits, PR into `main`; never push directly to `main`. Update docs in the same PR.

## Guardrails for the agent
- Do not delete or rewrite migrations that already ran; create new ones.
- Do not add paid services without a free fallback and an ADR.
- Run lint + typecheck + tests before saying a task is done.
- Ask before changing the SSE event contract (docs/API.md) or the DB schema.
- Keep secrets out of code, logs, prompts and test fixtures.

## Current status
- **Phase 0 (docs):** done. PR #1 (`phase-0-docs`).
- **Phase 1 (skeleton):** done, PR #2 (`phase-1-skeleton`). Backend: config validation, JSON logs, request IDs, body limits, `/health` `/ready` `/metrics`, Alembic baseline (pgvector), 10 pytest tests. Frontend: Next.js 16 App Router, Tailwind v4 with design tokens, reduced-motion hook, 7 Vitest tests, production build. CI, Dockerfiles, docker-compose.
- **Phase 2 (chat):** done on `phase-2-chat`. JWT auth with a dev session, RLS-protected conversations and messages (ADR 0006), LiteLLM failover router with Redis cooldowns, SSE chat stream, per-user and per-IP rate limits, conversation list/detail/delete, streaming chat UI with markdown. 52 backend and 29 frontend tests.
- **Phase 3 (brain):** done on `phase-3-brain` (stacked on phase-2-chat). Embeddings (hashing default, Ollama), hybrid recall with weighted scoring, rule-based perception, reflection with dedupe/conflict handling, ARQ worker (`worker` compose service), memories and check-ins API, RLS on new tables, retrieval eval set. Frontend memories screen and remembered chip not yet built. See docs/BRAIN.md (Phase 3 notes).
- **Known issues:** Docker images were not built in the sandbox (no Docker daemon); compose validated only. Real provider calls were not verified: the sandbox cannot reach LLM providers. The router was verified against a local Ollama-compatible server and a blocked Groq key (real failover on connection error).
