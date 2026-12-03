# ADR 0006: Row-level security for per-user data isolation

- **Status:** accepted
- **Date:** Phase 2

## Context

Every conversation, message and memory belongs to one user. An application-level filter (`WHERE user_id = ...`) is easy to forget in one query, and a single missing filter would leak another user's private data.

## Decision

Enforce isolation in Postgres with row-level security on user-owned tables (`conversations`, `messages`, later `memories`, `checkins`, and so on):

- Each policy compares the row's `user_id` with `current_setting('app.user_id')`.
- `FORCE ROW LEVEL SECURITY` applies the policy to the table owner too, so the application role cannot bypass it.
- The repository binds `app.user_id` with `set_config(..., is_local => true)` at the start of each method, so the binding lasts only for the current transaction.
- With no user bound, the policy returns no rows. A query that forgets to bind sees nothing rather than everything.
- The `users` table is an identity table without RLS. Only the auth layer writes to it.

## Alternatives considered

- **Application filters only.** Simpler, but relies on every query being correct.
- **A separate database role per user.** Strong, but does not scale to many users on free tiers.
- **Supabase-specific `auth.uid()` policies.** Good on Supabase, but ties the schema to one host. Our policies use a plain setting so tests run on any Postgres with pgvector.

## Consequences

- Tests prove the database itself refuses cross-user reads, updates and inserts (`backend/tests/test_rls.py`), not only the repository.
- Every new user-owned table needs its policy in the same migration. The checklist is in `CONTRIBUTING.md`.
- Connection pooling is safe because the binding is transaction-local. Never use session-level `SET` for this.
