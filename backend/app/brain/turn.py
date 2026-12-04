"""Memory steps of a turn: recall before the reply, reflection after it.

``recall_context`` builds the memory block for the system prompt.
``reflect_exchange`` runs the extraction call and writes memories. The worker runs it
(``reflection_mode="arq"``); tests and demos run it inline. Both paths use the same code.
"""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from app.brain.memory_scoring import ScoreInputs, score_memory
from app.brain.reflection import apply_extraction, build_extraction_messages, parse_extraction
from app.core.config import Settings
from app.models.memory import Memory
from app.repositories.memory import Candidate, MemoryRepository
from app.services.embeddings import Embedder
from app.services.llm_router import AllProvidersFailedError, LLMClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

logger = logging.getLogger("app.brain")

MAX_MEMORY_CHARS = 600


@dataclass(frozen=True)
class RecalledMemory:
    id: uuid.UUID
    type: str
    content: str
    score: float


def _hours_since(moment: datetime, now: datetime) -> float:
    return max(0.0, (now - moment).total_seconds() / 3600)


def _keyword_similarity(keyword_rank: float) -> float:
    # ts_rank is usually below 0.6 for short texts; scale it into the similarity range.
    return min(1.0, keyword_rank * 2)


def rank_candidates(
    candidates: list[Candidate], settings: Settings, now: datetime
) -> list[RecalledMemory]:
    scored: list[RecalledMemory] = []
    for candidate in candidates:
        memory = candidate.memory
        similarity = max(candidate.similarity, _keyword_similarity(candidate.keyword_rank))
        score = score_memory(
            ScoreInputs(
                similarity=similarity,
                hours_since_access=_hours_since(memory.last_accessed_at, now),
                importance=memory.importance,
                confidence=memory.confidence,
                memory_type=memory.type,
            ),
            settings,
        )
        scored.append(RecalledMemory(memory.id, memory.type, memory.content, score))
    scored.sort(key=lambda item: item.score, reverse=True)
    return scored[: settings.memory_top_k]


async def recall(
    repo: MemoryRepository,
    embedder: Embedder,
    settings: Settings,
    query: str,
    now: datetime,
) -> list[RecalledMemory]:
    vector = (await embedder.embed([query]))[0]
    candidates = await repo.retrieve(
        query, vector, settings.memory_top_k * 4, kinds=("semantic", "episodic")
    )
    ranked = rank_candidates(candidates, settings, now)
    rules = await repo.list_memories(
        kind="procedural", pinned=None, limit=settings.memory_procedural_limit, offset=0
    )
    rule_items = [RecalledMemory(rule.id, rule.type, rule.content, 1.0) for rule in rules]
    await repo.touch([item.id for item in ranked], now)
    return rule_items + ranked


def memory_block(items: list[RecalledMemory]) -> str | None:
    if not items:
        return None
    rules = [item for item in items if item.type == "procedural"]
    facts = [item for item in items if item.type != "procedural"]
    lines = ["Memory about this person (use it naturally; never recite it or invent to fill gaps):"]
    for fact in facts:
        lines.append(f"- {fact.content[:MAX_MEMORY_CHARS]}")
    if rules:
        lines.append("Standing preferences from this person (follow them):")
        lines.extend(f"- {rule.content[:MAX_MEMORY_CHARS]}" for rule in rules)
    return "\n".join(lines)


async def reflect_exchange(
    *,
    session_factory: async_sessionmaker[AsyncSession],
    llm: LLMClient,
    embedder: Embedder,
    settings: Settings,
    user_id: uuid.UUID,
    conversation_id: uuid.UUID,
    source_message_id: uuid.UUID,
    user_text: str,
    assistant_text: str,
) -> list[Memory]:
    """Extract and store memories from one exchange. Failures are logged and never raised."""
    now = datetime.now(UTC)
    raw_parts: list[str] = []
    try:
        async for token in llm.stream(build_extraction_messages(user_text, assistant_text)):
            raw_parts.append(token.text)
    except AllProvidersFailedError:
        logger.warning("reflection_skipped_providers_down")
        return []
    except Exception:
        logger.exception("reflection_llm_failed")
        return []

    extraction = parse_extraction("".join(raw_parts))
    if extraction is None:
        return []
    async with session_factory() as session:
        repo = MemoryRepository(session, user_id)
        saved = await apply_extraction(
            repo=repo,
            embedder=embedder,
            settings=settings,
            extraction=extraction,
            source_message_id=source_message_id,
            conversation_id=conversation_id,
            now=now,
        )
        await session.commit()
    logger.info("reflection_saved", extra={"count": len(saved)})
    return saved
