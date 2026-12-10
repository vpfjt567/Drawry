"""한주만화 API 요청·응답 및 주간 분석 출력 모델."""

import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field


class WeeklyComicAnalysisPanel(BaseModel):
    event_date: date
    scene: str = Field(min_length=1, max_length=700)


class WeeklyComicAnalysis(BaseModel):
    summary: str = Field(min_length=1, max_length=300)
    panels: list[WeeklyComicAnalysisPanel] = Field(min_length=4, max_length=4)


class WeeklyComicRequest(BaseModel):
    week_date: date


class WeeklyComicVisibilityUpdate(BaseModel):
    visibility: bool


class WeeklyComicResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    title: str | None
    summary: str | None
    img_url: str | None
    image_url: str | None = None
    visibility: bool
    start_date: date
    end_date: date


class WeeklyComicJobResponse(BaseModel):
    job_id: uuid.UUID
    start_date: date
    end_date: date
    status: str
    stage: str
    updated_at: datetime


class WeeklyComicWeekResponse(BaseModel):
    start_date: date
    end_date: date
    diary_count: int
    comic: WeeklyComicResponse | None = None
    job: WeeklyComicJobResponse | None = None


class WeeklyComicListResponse(BaseModel):
    items: list[WeeklyComicResponse]
