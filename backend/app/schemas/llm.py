"""LLM 모듈(최형승 담당)과의 계약 스키마.

스키마를 바꿀 때는 DB 컬럼·API 응답에 미치는 영향을 먼저 팀에 공유할 것.
"""
from pydantic import BaseModel, ConfigDict, Field


class SceneResult(BaseModel):
    # strict: "false" 같은 문자열을 bool로 자동 변환하지 않고 검증 실패로 처리
    model_config = ConfigDict(extra="ignore", strict=True)

    scene: str = Field(min_length=1, description="대표 장면 묘사(이미지 프롬프트용)")
    emotion: str = Field(min_length=1, description="오늘의 대표 감정")
    safety_flag: bool = Field(description="true면 그림 생성 대신 도움 기관 안내")
