"""Builds the system prompt for a turn: core persona plus the active mode overlay."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from app.brain.prompts.modes import MODE_OVERLAYS, Mode

_PERSONA_PATH = Path(__file__).parent / "prompts" / "persona.md"


@lru_cache
def core_persona() -> str:
    return _PERSONA_PATH.read_text(encoding="utf-8").strip()


def build_system_prompt(mode: Mode, *, voice: bool = False) -> str:
    parts = [core_persona(), MODE_OVERLAYS[mode]]
    if voice:
        parts.append(
            "Voice: this reply will be spoken aloud. Use short sentences, no markdown, no code "
            "blocks, and write numbers and units in words."
        )
    return "\n\n".join(parts)
