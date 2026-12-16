"""한주만화 API 요청·응답 및 주간 분석 출력 모델."""

import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field


class WeeklyComicAnalysisPanel(BaseModel):
    panel_number: int = Field(ge=1, le=4)
    event_date: date
    emotion: str = Field(min_length=1, max_length=120)
    emotion_intensity: int = Field(ge=1, le=10)
    keywords: list[str] = Field(default_factory=list)
    characters: list[str] = Field(default_factory=list)
    location: str = Field(default="unspecified", max_length=120)
    action: str = Field(min_length=1, max_length=220)
    mood: str = Field(min_length=1, max_length=120)
    display_summary: str = Field(min_length=1, max_length=180)


class WeeklyComicAnalysis(BaseModel):
    summary: str = Field(min_length=1, max_length=300)
    panels: list[WeeklyComicAnalysisPanel] = Field(min_length=4, max_length=4)
    protagonist_description: str = Field(min_length=1, max_length=160)


class WeeklyComicQualityReview(BaseModel):
    ratio_10_7: bool
    exactly_four_panels: bool
    layout_2x2: bool
    equal_panel_sizes: bool
    clear_panel_borders: bool
    theme_consistent: bool
    protagonist_consistent: bool
    emotion_and_keywords_match: bool
    visible_text_or_dates: bool
    speech_bubbles: bool
    unsupported_elements: bool
    score: int = Field(ge=0, le=100)
    issues: list[str] = Field(default_factory=list, max_length=8)

    @property
    def passed(self) -> bool:
        return (
            self.ratio_10_7
            and self.exactly_four_panels
            and self.layout_2x2
            and self.equal_panel_sizes
            and self.clear_panel_borders
            and self.theme_consistent
            and self.protagonist_consistent
            and self.emotion_and_keywords_match
            and not self.visible_text_or_dates
            and not self.speech_bubbles
            and not self.unsupported_elements
            and self.score >= 70
        )


class WeeklyComicPanelReview(BaseModel):
    core_event_matches: bool
    unsupported_major_event: bool
    gender_matches: bool
    text_or_bubbles_present: bool
    person_body_cropped: bool
    issue: str | None = Field(default=None, max_length=240)


class WeeklyComicAnalysisRequest(BaseModel):
    week_date: date


class WeeklyComicAnalysisResponse(BaseModel):
    start_date: date
    end_date: date
    diary_count: int
    analysis: WeeklyComicAnalysis
    source_diaries: list[dict]


class WeeklyComicRequest(BaseModel):
    week_date: date
    theme_id: int = Field(ge=1)
    visibility: bool
    analysis: WeeklyComicAnalysis
    source_diaries: list[dict] = Field(default_factory=list, max_length=7)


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
    error_message: str | None = None
    storage_path: str | None = None
    image_url: str | None = None
    generation_attempts: int = 0
    api_retries: int = 0
    quality_checked: bool = False
    quality_passed: bool | None = None
    quality_score: int | None = None
    quality_report: dict | None = None
    scene_json: WeeklyComicAnalysis | None = None
    final_prompt: str | None = None
    final_warning: str | None = None
    image_data_uri: str | None = None
    panel_results: list[dict] = Field(default_factory=list)


class WeeklyComicWeekResponse(BaseModel):
    start_date: date
    end_date: date
    diary_count: int
    comic: WeeklyComicResponse | None = None
    job: WeeklyComicJobResponse | None = None


class WeeklyComicListResponse(BaseModel):
    items: list[WeeklyComicResponse]
