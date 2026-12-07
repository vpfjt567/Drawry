"""일기 CRUD 요청·응답 형식. (일기 분석 결과 형식은 schemas/diary.py - 최형승 담당)"""
import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

# 그림 테마: services/image_theme.py 의 IMAGE_THEME_PROMPTS 키와 같아야 한다
Theme = Literal["크레파스", "수채화", "웹툰", "색연필"]
Visibility = Literal["private", "friends"]

CONTENT_MAX_LENGTH = 5000


def _check_not_blank(value: str) -> str:
    # 원문은 그대로 저장한다 (앞뒤 공백도 수정하지 않음). 공백만 있는 일기만 막는다.
    if not value.strip():
        raise ValueError("일기 내용이 비어 있습니다.")
    return value


class DiaryCreate(BaseModel):
    diary_date: date
    content: str = Field(min_length=1, max_length=CONTENT_MAX_LENGTH)
    theme: Theme | None = None
    visibility: Visibility = "private"

    @field_validator("content")
    @classmethod
    def content_not_blank(cls, value: str) -> str:
        return _check_not_blank(value)


class DiaryUpdate(BaseModel):
    """보낸 필드만 바꾼다. 날짜는 바꿀 수 없다."""

    content: str | None = Field(default=None, min_length=1, max_length=CONTENT_MAX_LENGTH)
    theme: Theme | None = None
    visibility: Visibility | None = None

    @field_validator("content")
    @classmethod
    def content_not_blank(cls, value: str | None) -> str | None:
        return None if value is None else _check_not_blank(value)

    @model_validator(mode="after")
    def at_least_one_field(self) -> "DiaryUpdate":
        if not self.model_fields_set:
            raise ValueError("수정할 내용이 없습니다.")
        return self


class DiaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    diary_date: date
    content: str
    theme: str | None
    visibility: str
    created_at: datetime
    updated_at: datetime


class DiaryListResponse(BaseModel):
    items: list[DiaryResponse]
    page: int
    size: int
    total: int
