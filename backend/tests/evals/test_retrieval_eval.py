"""Retrieval eval: does the right memory come back for a paraphrase-free query?

This is a small, deterministic set that runs in plain CI with the hashing embedder (no keys,
no network). It measures recall@1 and recall@3 over the ranking used by the brain. It does not
measure paraphrase recall; the ADR records that limit. Larger evals with a semantic embedder
belong under the ``evals`` marker.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from types import SimpleNamespace

from app.brain.turn import rank_candidates
from app.core.config import Settings
from app.repositories.memory import Candidate
from app.services.embeddings import HashingEmbedder

CASES: list[tuple[str, list[str], str]] = [
    ("where do I live now", ["The user lives in Pune.", "The user owns a grey cat."], "Pune"),
    (
        "what is my cat called",
        ["The user owns a grey cat named Miso.", "The user lives in Pune."],
        "Miso",
    ),
    (
        "what does my sister do for work",
        ["The user's sister is a nurse in Leeds.", "The user likes jazz."],
        "nurse",
    ),
    (
        "which language do I code in",
        ["The user codes mostly in Python.", "The user runs marathons."],
        "Python",
    ),
    (
        "when is my exam",
        ["The user has an exam on the 14th of March.", "The user moved to Pune."],
        "14th",
    ),
    (
        "what instrument do I play",
        ["The user plays the cello on weekends.", "The user lives in Pune."],
        "cello",
    ),
]


async def _recall_rank(query: str, facts: list[str], settings: Settings) -> list[str]:
    embedder = HashingEmbedder(settings.embedding_dimensions)
    vectors = await embedder.embed([query, *facts])
    query_vector, fact_vectors = vectors[0], vectors[1:]
    now = datetime.now(UTC)
    candidates = []
    for fact, vector in zip(facts, fact_vectors, strict=True):
        similarity = sum(a * b for a, b in zip(query_vector, vector, strict=True))
        memory = SimpleNamespace(
            id=uuid.uuid4(),
            type="semantic",
            content=fact,
            importance=6,
            confidence=0.9,
            last_accessed_at=now,
        )
        candidates.append(Candidate(memory=memory, similarity=similarity, keyword_rank=0.0))  # type: ignore[arg-type]
    ranked = rank_candidates(candidates, settings.model_copy(update={"memory_top_k": 3}), now)
    return [item.content for item in ranked]


async def test_recall_at_1_over_the_small_set() -> None:
    settings = Settings(_env_file=None)  # type: ignore[call-arg]
    hits = 0
    for query, facts, expected_fragment in CASES:
        top = (await _recall_rank(query, facts, settings))[0]
        if expected_fragment in top:
            hits += 1
    recall_at_1 = hits / len(CASES)
    assert recall_at_1 >= 0.8, f"recall@1 dropped to {recall_at_1:.2f}"


async def test_recall_at_3_includes_the_answer() -> None:
    settings = Settings(_env_file=None)  # type: ignore[call-arg]
    for query, facts, expected_fragment in CASES:
        ranked = await _recall_rank(query, facts, settings)
        assert any(expected_fragment in item for item in ranked), query
