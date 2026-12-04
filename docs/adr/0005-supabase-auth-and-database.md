# ADR 0005: Supabase for auth and hosted Postgres (Neon as alternative)

- **Status:** accepted (auth provider choice confirmed by owner before Phase 2)
- **Date:** Phase 0

## Context

Optimus needs email magic link and Google OAuth, a hosted Postgres with pgvector, and row-level security for per-user isolation. All must be free to start.

## Decision

Use **Supabase** for Postgres (with pgvector) and **Supabase Auth** for sign-in. Use Supabase's row-level security as the enforcement point for per-user data isolation, with the backend also filtering by `user_id`.

Neon is the documented alternative database. Auth.js is the documented alternative auth provider. Both are selectable by config (`AUTH_PROVIDER`) and by `DATABASE_URL`, but only Supabase is tested end to end.

## Alternatives considered

- **Auth.js only.** Open source and flexible, but we would build session storage and RLS-equivalent checks ourselves.
- **Clerk or Auth0.** Excellent, but free tiers are limited and the vendor lock-in is higher.
- **Neon only.** Good Postgres, but auth would be separate.

## Consequences

- Supabase free projects pause after inactivity. The deploy guide documents the keep-alive approach.
- RLS policies are versioned in Alembic migrations and tested in CI (a user cannot read another user's rows).
- The backend verifies Supabase JWTs with the project's JWT secret. The secret lives only in config.
- Owner decision needed: confirm this choice before Phase 2 (see docs/PRD.md section 8).
