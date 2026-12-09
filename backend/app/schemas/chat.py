import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class ChatRequest(BaseModel):
    content: str = Field(min_length=1, max_length=4000)
    conversation_id: uuid.UUID | None = None

    @field_validator("content")
    @classmethod
    def content_not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("메시지를 입력해 주세요.")
        return value


class ChatMessageResponse(BaseModel):
    message_id: uuid.UUID
    role: Literal["user", "assistant"]
    content: str
    created_at: datetime


class ChatAction(BaseModel):
    type: Literal["open_diary", "write_diary"]
    label: str
    diary_id: uuid.UUID | None = None
    diary_date: date | None = None


class ChatResponse(BaseModel):
    conversation_id: uuid.UUID
    reply: str
    actions: list[ChatAction] = Field(default_factory=list)


class ChatHistoryResponse(BaseModel):
    conversation_id: uuid.UUID | None
    messages: list[ChatMessageResponse]
