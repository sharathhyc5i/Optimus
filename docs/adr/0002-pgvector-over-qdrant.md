# ADR 0002: pgvector over a dedicated vector database

- **Status:** accepted
- **Date:** Phase 0

## Context

Memories need both relational data (users, conversations, types, timestamps, deletion, row-level security) and vector similarity search. The stack must be free to run.

## Decision

Store embeddings in **PostgreSQL with pgvector**, using an HNSW index. Hosted on Supabase or Neon, locally via Docker Compose.

## Alternatives considered

- **Qdrant (self-hosted or cloud).** Fast and feature-rich, but a second data store to keep consistent with Postgres, and separate access control for per-user isolation.
- **Chroma or FAISS.** Good for prototypes; weak on multi-user isolation and durability in production.
- **Pinecone.** Paid for most usage; not free-first.

## Consequences

- One database for relational data, vectors and full-text search (used for the keyword pass in retrieval).
- Row-level security applies to memory vectors the same way as to every other table, which keeps per-user isolation in one place.
- Performance is adequate at personal-companion scale (thousands of memories per user). If recall latency exceeds budget at larger scale, revisit with a new ADR.
- Requires the `vector` extension. Supabase and Neon both provide it on the free tier (verify in Phase 1).
