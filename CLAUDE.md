# CLAUDE.md: Project memory for AI coding agents

## Project
Optimus (repo: github.com/sharathhy/OptimusAssitant): a production-ready AI companion (Friend / Colleague / Assistant modes) with long-term memory, voice, and a living animated UI. Free-first stack.

## Commands
- Dev (all):        docker compose up
- Frontend:         cd frontend && pnpm dev | pnpm test | pnpm lint | pnpm typecheck | pnpm e2e
- Backend:          cd backend && uv run fastapi dev app/main.py | uv run pytest | uv run ruff check . | uv run mypy app
- Migrations:       cd backend && uv run alembic revision --autogenerate -m "msg" && uv run alembic upgrade head
- Evals:            cd backend && uv run pytest tests/evals -m evals

(Commands marked above become real in Phase 1. Until then, this file describes the target state.)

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
- **Phase 0 (docs):** in progress on branch `phase-0-docs`. Docs written, awaiting push and approval.
- **Next:** Phase 1 (skeleton & infrastructure) on branch `phase-1-skeleton`, after Phase 0 is approved and merged.
- **Known issues:** none yet. The repo has no app code.
