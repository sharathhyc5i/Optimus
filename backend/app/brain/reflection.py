"""Reflection: turn a finished exchange into memory writes.

The extraction LLM call returns JSON that is validated here. Invalid output is dropped and
logged; it never reaches the user. Writes are deduplicated and conflicts are resolved:

- similarity >= dedupe threshold: the same fact is already known, so confirm it.
- similarity in [conflict threshold, dedupe): if the extraction says it supersedes the old fact,
  write the new one and mark the old one superseded. Otherwise write it as a new memory.
- otherwise: write a new memory.

The extraction call also makes the contradiction judgement (``supersedes_similar``). This
saves one LLM call per fact, at the cost of relying on the extraction prompt.
"""

from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timedelta
from typing import Any

from app.core.config import Settings
from app.models.memory import Memory
from app.repositories.memory import MemoryRepository
from app.services.embeddings import Embedder
from app.services.llm_router import ChatMessage
from pydantic import BaseModel, Field, ValidationError

logger = logging.getLogger("app.reflection")

EXTRACTION_SYSTEM_PROMPT = """You extract durable memories from one exchange between a person \
(USER) and their AI companion.

Return ONLY a JSON object, no prose, matching this shape:
{
  "importance": 1-10,
  "facts": [
    {"content": "third person, one sentence", "confidence": 0.0-1.0,
     "importance": 1-10, "supersedes_similar": true|false}
  ],
  "rules": [
    {"content": "imperative, e.g. Keep answers short."}
  ],
  "check_ins": [
    {"prompt": "question to ask later", "due_in_days": 0-60}
  ]
}
Field meanings:
- importance: how much this exchange matters to the person's life or work.
- facts: things the USER stated about themselves (identity, work, relationships, goals,
  preferences, wellbeing they chose to share).
- rules: how the USER wants the companion to respond (tone, length, language).
- check_ins: future events the USER mentioned that deserve a follow-up.
Rules:
- Store only what the USER said. Never store what the assistant said or guessed.
- Never store passwords, keys, card numbers, or other secrets.
- Set "supersedes_similar" to true only when the USER corrects or updates an earlier fact
  about themselves (for example "I moved to Pune").
- Return empty lists when there is nothing worth keeping. Small talk usually has none."""

_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.MULTILINE)


class ExtractedFact(BaseModel):
    content: str = Field(min_length=3, max_length=300)
    confidence: float = Field(default=0.8, ge=0.0, le=1.0)
    importance: int = Field(default=5, ge=1, le=10)
    supersedes_similar: bool = False


class ExtractedRule(BaseModel):
    content: str = Field(min_length=3, max_length=300)


class ExtractedCheckIn(BaseModel):
    prompt: str = Field(min_length=3, max_length=200)
    due_in_days: int = Field(default=1, ge=0, le=60)


class Extraction(BaseModel):
    importance: int = Field(default=5, ge=1, le=10)
    facts: list[ExtractedFact] = Field(default_factory=list, max_length=8)
    rules: list[ExtractedRule] = Field(default_factory=list, max_length=3)
    check_ins: list[ExtractedCheckIn] = Field(default_factory=list, max_length=3)


def parse_extraction(raw: str) -> Extraction | None:
    """Parse the model's reply. Returns None for anything that is not valid extraction JSON."""
    cleaned = _FENCE.sub("", raw).strip()
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start == -1 or end <= start:
        logger.warning("extraction_no_json")
        return None
    try:
        data: Any = json.loads(cleaned[start : end + 1])
        return Extraction.model_validate(data)
    except (json.JSONDecodeError, ValidationError):
        logger.warning("extraction_invalid")
        return None


def build_extraction_messages(user_text: str, assistant_text: str) -> list[ChatMessage]:
    exchange = f"USER: {user_text}\nASSISTANT: {assistant_text}"
    return [
        ChatMessage(role="system", content=EXTRACTION_SYSTEM_PROMPT),
        ChatMessage(role="user", content=exchange),
    ]


async def apply_extraction(
    *,
    repo: MemoryRepository,
    embedder: Embedder,
    settings: Settings,
    extraction: Extraction,
    source_message_id: Any,
    conversation_id: Any,
    now: datetime,
) -> list[Memory]:
    """Write the extraction. Returns the memories that are new (not confirmations)."""
    saved: list[Memory] = []

    async def write(
        kind: str, content: str, importance: int, confidence: float, supersedes: bool
    ) -> None:
        vector = (await embedder.embed([content]))[0]
        neighbours = await repo.nearest(kind, vector, k=1)
        if neighbours:
            best, similarity = neighbours[0]
            if similarity >= settings.memory_dedupe_threshold:
                await repo.confirm(best, now=now)
                return
            if supersedes and similarity >= settings.memory_conflict_threshold:
                new = await repo.insert(
                    kind,
                    content,
                    vector,
                    importance=importance,
                    confidence=confidence,
                    source_message_id=source_message_id,
                    conversation_id=conversation_id,
                    now=now,
                )
                await repo.mark_superseded(best, new.id)
                saved.append(new)
                return
        new = await repo.insert(
            kind,
            content,
            vector,
            importance=importance,
            confidence=confidence,
            source_message_id=source_message_id,
            conversation_id=conversation_id,
            now=now,
        )
        saved.append(new)

    for fact in extraction.facts:
        await write(
            "semantic", fact.content, fact.importance, fact.confidence, fact.supersedes_similar
        )
    for rule in extraction.rules:
        await write("procedural", rule.content, 6, 0.8, False)
    for check in extraction.check_ins:
        await repo.add_checkin(
            prompt=check.prompt,
            due_at=now + timedelta(days=check.due_in_days),
            source_memory_id=None,
            now=now,
        )
    return saved
