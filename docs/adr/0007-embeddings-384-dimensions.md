# ADR 0007: Embeddings are 384-dimensional, with a free local default

Status: accepted (Phase 3)

## Context
Memory retrieval needs vectors. The brain must run with no paid service and no internet
access beyond the chosen LLM providers. Model downloads (fastembed, sentence-transformers)
depend on external hosts that a local or CI environment may not reach.

## Decision
- The `memories.embedding` column is `vector(384)`. This size matches common small
  sentence-embedding models (for example `all-MiniLM-L6-v2`, and `nomic-embed-text` truncated
  with Matryoshka dimensions if needed).
- Two providers implement the `Embedder` protocol in `app/services/embeddings.py`:
  - `hashing` (default): deterministic, offline. Uses word, word-pair and character-trigram
    features hashed into 384 buckets, L2-normalised. It finds memories that share vocabulary.
    It does not understand paraphrase.
  - `ollama`: calls `/api/embed` on the local Ollama server. Semantic. Recommended wherever
    Ollama runs.
- `EMBEDDING_DIMENSIONS` must equal 384. Config validation rejects any other value, so the
  setting cannot drift from the column type.
- Changing dimensions later needs a new migration, a column rebuild and a re-embed job.

## Consequences
- Retrieval quality depends on the provider. With `hashing`, paraphrase recall is weak; the
  eval set in `backend/tests/evals/` measures this honestly rather than hiding it.
- No download at startup, so the API and worker start in an offline sandbox.
- A future local model (fastembed) can be added as a third provider without a schema change
  if it outputs 384 dimensions.
