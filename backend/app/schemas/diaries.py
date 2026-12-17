"""일기 CRUD 요청·응답 형식. (일기 분석 결과 형식은 schemas/diary.py - 최형승 담당)"""
import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

TITLE_MAX_LENGTH = 30
CONTENT_MAX_LENGTH = 1000


def _check_not_blank(value: str) -> str:
    # 원문은 그대로 저장한다 (앞뒤 공백도 수정하지 않음). 공백만 있는 일기만 막는다.
    if not value.strip():
        raise ValueError("일기 내용이 비어 있습니다.")
    return value


class DiaryCreate(BaseModel):
    diary_date: date
    title: str = Field(min_length=1, max_length=TITLE_MAX_LENGTH)
    content: str = Field(min_length=1, max_length=CONTENT_MAX_LENGTH)
    visibility: bool = False  # 게시 여부 (기본 비공개)
    # 그림 미리보기 ID. 없으면(null) 그림 없이 글만 저장한다 (2026-12-15, 그림 생성 횟수 제한 대응)
    image_preview_id: str | None = None
    font_id: int | None = Field(default=None, ge=1)

    @field_validator("title")
    @classmethod
    def title_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("일기 제목이 비어 있습니다.")
        return value

    @field_validator("content")
    @classmethod
    def content_not_blank(cls, value: str) -> str:
        return _check_not_blank(value)


class DiaryDraftSave(BaseModel):
    diary_date: date
    title: str | None = Field(default=None, max_length=TITLE_MAX_LENGTH)
    content: str = Field(default="", max_length=CONTENT_MAX_LENGTH)
    visibility: bool = True
    font_id: int | None = Field(default=None, ge=1)


class DiaryUpdate(BaseModel):
    """보낸 필드만 바꾼다. 날짜는 바꿀 수 없다."""

    title: str | None = Field(default=None, max_length=TITLE_MAX_LENGTH)
    content: str | None = Field(default=None, min_length=1, max_length=CONTENT_MAX_LENGTH)
    visibility: bool | None = None
    font_id: int | None = Field(default=None, ge=1)
    image_preview_id: str | None = None
    # true면 저장된 그림을 지우고 텍스트 일기로 바꾼다 (AI 코멘트·감정 분석은 유지)
    remove_image: bool = False

    @field_validator("content")
    @classmethod
    def content_not_blank(cls, value: str | None) -> str | None:
        return None if value is None else _check_not_blank(value)

    @model_validator(mode="after")
    def at_least_one_field(self) -> "DiaryUpdate":
        if not self.model_fields_set:
            raise ValueError("수정할 내용이 없습니다.")
        if self.remove_image and self.image_preview_id:
            raise ValueError("그림 삭제(remove_image)와 새 그림(image_preview_id)은 함께 보낼 수 없습니다.")
        return self


class DiaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    diary_date: date
    title: str | None
    content: str
    visibility: bool
    status: str = "completed"
    font_id: int | None = None
    font_family: str | None = None
    img_url: str | None
    image_url: str | None = None
    ai_review: str | None = None
    # AI가 분석한 감정 (원문 그대로)과 강도(1~10). 분석 전이거나 친구 일기면 null
    emotion: str | None = None
    emotion_rate: int | None = None
    # 드로리 표정 분류: joy / sadness / anger / fear / disgust / anxiety / tired / calm(기본) → /img/drori/{값}.svg
    emotion_category: str = "calm"
    created_at: datetime
    updated_at: datetime


class DiaryListResponse(BaseModel):
    items: list[DiaryResponse]
    page: int
    size: int
    total: int


class DiaryCalendarItemResponse(BaseModel):
    id: uuid.UUID
    diary_date: date
    title: str | None
    status: str = "completed"
    image_url: str | None = None


class DiaryCalendarResponse(BaseModel):
    items: list[DiaryCalendarItemResponse]


# ---------------------------------------------------------------- 감정 통계
class EmotionStatItem(BaseModel):
    category: str  # joy / sadness / anger / fear / disgust / anxiety / tired / calm (드로리 이미지 이름)
    label: str  # 기쁨, 슬픔 ...
    count: int


class EmotionStatsResponse(BaseModel):
    month: str  # 'YYYY-MM'
    total: int  # 분석된 일기 수
    top_category: str | None  # 가장 많은 감정 (일기가 없으면 null)
    items: list[EmotionStatItem]  # 7가지 모두, 항상 같은 순서 (0개 포함)


# ---------------------------------------------------------------- 그림 상태 (폴링)
class HelpContact(BaseModel):
    name: str
    phone: str
    description: str


class SafetyHelp(BaseModel):
    message: str
    contacts: list[HelpContact]


class DiaryImageStatusResponse(BaseModel):
    """GET /diaries/{id}/image 응답. 프론트는 image_status가 done/failed가 될 때까지 폴링한다."""

    diary_id: uuid.UUID
    image_status: str  # pending | processing | done | failed
    img_url: str | None  # done일 때만
    image_error: str | None  # failed일 때 원인 코드
    retryable: bool  # 재시도 버튼을 보여 줄지
    safety_help: SafetyHelp | None = None  # image_error가 SAFETY_FLAGGED일 때만 (그림 대신 도움 기관 안내)
