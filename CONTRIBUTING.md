# Contributing

Thanks for your interest in Optimus. This project is pre-release and developed phase by phase.

## Workflow

1. Branch from `main`. One branch per phase or feature, for example `phase-1-skeleton` or `feat/voice-vad`.
2. Use **Conventional Commits**: `feat:`, `fix:`, `docs:`, `chore:`, `test:`, `ci:`, `refactor:`. Keep commits small and focused.
3. Update the relevant docs in the same PR (`docs/API.md` for endpoints, `docs/DESIGN_SYSTEM.md` for tokens, `docs/BRAIN.md` for brain behaviour, and an ADR for any significant decision).
4. Open a PR into `main` using the PR template. Include a test checklist and screenshots or GIFs for UI changes.
5. Never push directly to `main`.

## Before you open a PR

Run the checks for the part you touched:

```bash
# Backend
cd backend && uv run ruff check . && uv run mypy app && uv run pytest

# Frontend
cd frontend && pnpm lint && pnpm typecheck && pnpm test
```

Install the pre-commit hooks once (available from Phase 1):

```bash
pre-commit install
```

The hooks run gitleaks, ruff, eslint and prettier.

## Standards

- **TypeScript:** strict mode, no `any`.
- **Python:** fully typed, Pydantic v2 for all input and output.
- **Models, keys and URLs:** never hardcoded. Use settings.
- **LLM calls:** only through `services/llm_router.py`.
- **Tools:** each needs a Pydantic schema, a timeout, tests and an allow-list entry.
- **Motion:** use the tokens in `docs/DESIGN_SYSTEM.md` and the `useMotionPreference()` hook.
- **Migrations:** never edit a migration that has run. Add a new one.
- **Secrets:** never in code, logs, prompts or test fixtures.

## Tests

- Backend: pytest. Unit and API tests mock the LLM. Evals live under `backend/tests/evals` and run with `-m evals`.
- Frontend: Vitest and React Testing Library for components and hooks; Playwright for end-to-end flows.

## Licence

By contributing you agree that your contribution is released under the MIT licence.
