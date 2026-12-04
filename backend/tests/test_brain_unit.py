"""Pure brain logic: embeddings, ranking, perception, extraction parsing and prompt blocks."""

from __future__ import annotations

import math
import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from app.brain.memory_scoring import ScoreInputs, score_memory
from app.brain.perception import perceive_text
from app.brain.reflection import parse_extraction
from app.brain.turn import RecalledMemory, memory_block, rank_candidates
from app.core.config import Settings
from app.repositories.memory import Candidate
from app.services.embeddings import HashingEmbedder


def _settings(**overrides: object) -> Settings:
    return Settings(_env_file=None, **overrides)  # type: ignore[call-arg]


async def test_hashing_embedder_is_unit_length_and_384_dims() -> None:
    embedder = HashingEmbedder(384)
    [vector] = await embedder.embed(["I moved to Pune last year"])
    assert len(vector) == 384
    assert math.isclose(math.sqrt(sum(v * v for v in vector)), 1.0, rel_tol=1e-9)


async def test_hashing_embedder_ranks_shared_vocabulary_higher() -> None:
    embedder = HashingEmbedder(384)
    query, near, far = await embedder.embed(
        ["where do I live now", "I live in Pune now", "my cat likes sunny windows"]
    )
    similarity = lambda a, b: sum(x * y for x, y in zip(a, b, strict=True))  # noqa: E731
    assert similarity(query, near) > similarity(query, far)


async def test_hashing_embedder_handles_empty_text() -> None:
    [vector] = await HashingEmbedder(384).embed([""])
    assert len(vector) == 384
    assert vector[0] == 1.0


def test_scoring_prefers_similar_recent_important_memories() -> None:
    settings = _settings()
    base = ScoreInputs(0.8, 1.0, 7, 0.9, "semantic")
    assert score_memory(base, settings) > score_memory(
        ScoreInputs(0.2, 1.0, 7, 0.9, "semantic"), settings
    )
    assert score_memory(base, settings) > score_memory(
        ScoreInputs(0.8, 24 * 90, 7, 0.9, "semantic"), settings
    )
    assert (
        score_memory(base, settings)
        > score_memory(ScoreInputs(0.8, 1.0, 7, 0.9, "semantic"), settings) * 0.99 - 1
    )  # sanity: finite numbers only


def test_scoring_scales_by_confidence() -> None:
    settings = _settings()
    high = score_memory(ScoreInputs(0.8, 1.0, 5, 1.0, "semantic"), settings)
    low = score_memory(ScoreInputs(0.8, 1.0, 5, 0.5, "semantic"), settings)
    assert math.isclose(low, high * 0.5, rel_tol=1e-9)


def test_episodic_memories_decay_more_slowly_than_semantic() -> None:
    settings = _settings()
    semantic = score_memory(ScoreInputs(0.5, 500, 5, 1.0, "semantic"), settings)
    episodic = score_memory(ScoreInputs(0.5, 500, 5, 1.0, "episodic"), settings)
    assert episodic > semantic


def _candidate(content: str, similarity: float, importance: int, hours: float) -> Candidate:
    now = datetime.now(UTC)
    memory = SimpleNamespace(
        id=uuid.uuid4(),
        type="semantic",
        content=content,
        importance=importance,
        confidence=1.0,
        last_accessed_at=now - timedelta(hours=hours),
    )
    return Candidate(memory=memory, similarity=similarity, keyword_rank=0.0)  # type: ignore[arg-type]


def test_rank_candidates_orders_and_truncates_to_top_k() -> None:
    settings = _settings(memory_top_k=2)
    now = datetime.now(UTC)
    ranked = rank_candidates(
        [
            _candidate("far", 0.1, 3, 500),
            _candidate("best", 0.95, 9, 1),
            _candidate("middle", 0.6, 5, 10),
        ],
        settings,
        now,
    )
    assert [item.content for item in ranked] == ["best", "middle"]


def test_memory_block_separates_rules_and_facts() -> None:
    items = [
        RecalledMemory(uuid.uuid4(), "semantic", "Lives in Pune", 0.9),
        RecalledMemory(uuid.uuid4(), "procedural", "Keep answers short.", 1.0),
    ]
    block = memory_block(items)
    assert block is not None
    assert "- Lives in Pune" in block
    assert "Standing preferences" in block
    assert "- Keep answers short." in block
    assert memory_block([]) is None


@pytest.mark.parametrize(
    "text, intent, emotion",
    [
        ("What should I cook tonight?", "question", "neutral"),
        ("Remind me to call mum at 6", "request", "neutral"),
        ("I'm so anxious about the deadline", "statement", "concerned"),
        ("Hey", "smalltalk", "neutral"),
    ],
)
def test_perception_classifies_intent_and_emotion(text: str, intent: str, emotion: str) -> None:
    result = perceive_text(text)
    assert result.intent == intent
    assert result.emotion == emotion


def test_perception_detects_urgency_and_mode_switch() -> None:
    urgent = perceive_text("I need this fixed ASAP")
    assert urgent.urgency == "high"
    switch = perceive_text("Please switch to colleague mode")
    assert switch.mode_switch == "colleague"


def test_parse_extraction_accepts_fenced_json() -> None:
    raw = '```json\n{"importance": 7, "facts": [{"content": "User moved to Pune.", '
    raw += '"confidence": 0.9, "importance": 8, "supersedes_similar": true}], "rules": []}\n```'
    extraction = parse_extraction(raw)
    assert extraction is not None
    assert extraction.facts[0].supersedes_similar is True


@pytest.mark.parametrize("raw", ["", "no json here", "{not json}", '{"facts": [{"content": "x"}]}'])
def test_parse_extraction_drops_invalid_output(raw: str) -> None:
    assert parse_extraction(raw) is None


def test_embedding_dimensions_must_be_384() -> None:
    with pytest.raises(ValueError, match="384"):
        _settings(embedding_dimensions=768)
