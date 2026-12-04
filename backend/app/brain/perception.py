"""Perceive step: intent, urgency, emotion and any explicit request to switch mode.

Rule-based on purpose. It runs on every turn, so it must be instant and deterministic. An LLM
classifier can replace the emotion part later without changing the event contract.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal

Mode = Literal["friend", "colleague", "assistant"]
Emotion = Literal["neutral", "calm", "joyful", "focused", "concerned"]

_EMOTION_WORDS: dict[Emotion, tuple[str, ...]] = {
    "concerned": (
        "anxious",
        "worried",
        "stressed",
        "scared",
        "overwhelmed",
        "sad",
        "upset",
        "afraid",
        "nervous",
        "lonely",
    ),
    "joyful": ("happy", "excited", "great", "awesome", "thrilled", "glad", "love", "yay"),
    "focused": (
        "debug",
        "code",
        "design",
        "architecture",
        "deadline",
        "bug",
        "refactor",
        "review",
        "focus",
    ),
    "calm": ("calm", "relaxed", "peaceful", "chill", "quiet"),
}
_VALENCE_AROUSAL: dict[Emotion, tuple[float, float]] = {
    "neutral": (0.0, 0.2),
    "calm": (0.3, 0.1),
    "joyful": (0.7, 0.6),
    "focused": (0.1, 0.5),
    "concerned": (-0.6, 0.6),
}
_REQUEST_VERBS = re.compile(
    r"^(please\s+)?(remind|set|find|search|look up|summari[sz]e|plan|write|draft|check"
    r"|book|create|make|schedule|add|note)\b",
    re.IGNORECASE,
)
_QUESTION_WORDS = re.compile(
    r"^(what|why|how|when|where|who|which|is|are|can|could|do|does|should|would)\b", re.IGNORECASE
)
_URGENT = re.compile(
    r"\b(urgent|asap|right now|immediately|emergency|today itself)\b", re.IGNORECASE
)
_MODE_SWITCH = re.compile(
    r"\b(?:switch|change|go)\s+(?:to\s+)?(friend|colleague|assistant)\s+mode\b", re.IGNORECASE
)


@dataclass(frozen=True)
class Perception:
    intent: Literal["question", "request", "smalltalk", "statement"]
    urgency: Literal["low", "normal", "high"]
    emotion: Emotion
    valence: float
    arousal: float
    mode_switch: Mode | None


def perceive_text(text: str) -> Perception:
    stripped = text.strip()
    words = stripped.split()
    if stripped.endswith("?") or _QUESTION_WORDS.match(stripped):
        intent: Literal["question", "request", "smalltalk", "statement"] = "question"
    elif _REQUEST_VERBS.match(stripped):
        intent = "request"
    elif len(words) <= 3:
        intent = "smalltalk"
    else:
        intent = "statement"

    lowered = stripped.lower()
    urgency: Literal["low", "normal", "high"] = "high" if _URGENT.search(stripped) else "normal"

    emotion: Emotion = "neutral"
    for label, keywords in _EMOTION_WORDS.items():
        if any(re.search(rf"\b{re.escape(k)}", lowered) for k in keywords):
            emotion = label
            break
    valence, arousal = _VALENCE_AROUSAL[emotion]

    switch = _MODE_SWITCH.search(stripped)
    mode_switch: Mode | None = switch.group(1).lower() if switch else None  # type: ignore[assignment]
    return Perception(intent, urgency, emotion, valence, arousal, mode_switch)
