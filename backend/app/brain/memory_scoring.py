"""Ranking for recalled memories: the Generative Agents formula, scaled by confidence.

    base  = w_sim * similarity + w_rec * recency + w_imp * importance / 10
    score = base * confidence
    recency = decay ** hours_since_last_access   (episodic memories decay more slowly)

Weights and decay rates come from settings, so they can be tuned without code changes.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.core.config import Settings


@dataclass(frozen=True)
class ScoreInputs:
    similarity: float
    hours_since_access: float
    importance: int
    confidence: float
    memory_type: str


def recency_factor(hours: float, memory_type: str, settings: Settings) -> float:
    decay = (
        settings.memory_episodic_decay_per_hour
        if memory_type == "episodic"
        else settings.memory_recency_decay_per_hour
    )
    return float(decay ** max(0.0, hours))


def score_memory(inputs: ScoreInputs, settings: Settings) -> float:
    similarity = min(1.0, max(0.0, inputs.similarity))
    recency = recency_factor(inputs.hours_since_access, inputs.memory_type, settings)
    importance = min(10, max(1, inputs.importance)) / 10
    base = (
        settings.memory_weight_similarity * similarity
        + settings.memory_weight_recency * recency
        + settings.memory_weight_importance * importance
    )
    total_weight = (
        settings.memory_weight_similarity
        + settings.memory_weight_recency
        + settings.memory_weight_importance
    )
    return (base / total_weight) * min(1.0, max(0.0, inputs.confidence))
