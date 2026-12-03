"""Request and response models for memories and check-ins."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

MemoryKind = Literal["episodic", "semantic", "procedural"]


class MemoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    type: MemoryKind
    content: str
    importance: int
    confidence: float
    pinned: bool
    created_at: datetime
    last_accessed_at: datetime


class MemoryPage(BaseModel):
    items: list[MemoryOut]


class MemoryPatch(BaseModel):
    content: str | None = Field(default=None, min_length=3, max_length=300)
    pinned: bool | None = None


class WipeRequest(BaseModel):
    confirm: Literal["DELETE MY MEMORIES"]


class CheckInOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    prompt: str
    due_at: datetime
    status: str


class CheckInPatch(BaseModel):
    status: Literal["done", "dismissed"]
