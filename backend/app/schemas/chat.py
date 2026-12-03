"""Request and response schemas for chat and conversations."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ChatStreamRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    conversation_id: uuid.UUID | None = None
    message: str = Field(min_length=1)
    input_source: Literal["text", "voice"] = "text"
    mode: Literal["friend", "colleague", "assistant"] | None = None


class ConversationSummary(BaseModel):
    id: uuid.UUID
    title: str
    mode: str
    created_at: datetime
    updated_at: datetime


class ConversationPage(BaseModel):
    items: list[ConversationSummary]
    next_cursor: str | None


class MessageOut(BaseModel):
    id: uuid.UUID
    role: Literal["user", "assistant"]
    content: str
    provider: str | None
    created_at: datetime


class ConversationDetail(ConversationSummary):
    messages: list[MessageOut]


class DevSessionOut(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"  # noqa: S105 - OAuth token type, not a secret
    expires_in: int
    user_id: uuid.UUID


class MeOut(BaseModel):
    id: uuid.UUID
