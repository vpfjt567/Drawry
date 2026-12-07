"""diary_analyses (UML: Diaries_AI_analysis): 일기 1개당 AI 분석 결과 1개.
ORM 클래스명은 DiaryAnalysisResult (LLM 출력용 Pydantic DiaryAnalysis와 구분).
- emotion, emotion_rate, keywords: 챗봇 검색에 쓰려고 컬럼으로 뺐다
- analyzed_data: 그 밖의 LLM 출력 전체 (image_prompt, ai_summaries, ai_review 등)
"""
import uuid
from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, SmallInteger, String, Text, func
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base


class DiaryAnalysisResult(Base):
    __tablename__ = "diary_analyses"
    __table_args__ = (
        CheckConstraint("emotion_rate BETWEEN 1 AND 5", name="ck_diary_analyses_emotion_rate"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    diary_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("diaries.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    emotion: Mapped[str] = mapped_column(String(20), nullable=False)
    emotion_rate: Mapped[int] = mapped_column(SmallInteger, nullable=False)  # 1~5
    keywords: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False, server_default="{}")
    analyzed_data: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default="{}")
    # 위기 신호 여부. NULL = 아직 판단 안 함 (false로 기본값을 두지 않는다)
    safety_flag: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
