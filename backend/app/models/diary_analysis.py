#일기 내용 바탕 JSON추출
import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, SmallInteger, String, Text, func
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base


class DiaryAnalysisResult(Base):
    __tablename__ = "diaries_ai_analysis"
    __table_args__ = (
        CheckConstraint("emotion_rate BETWEEN 1 AND 10", name="ck_diaries_ai_analysis_emotion_rate"),
    )

    id: Mapped[uuid.UUID] = mapped_column("analysis_id", UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    diary_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("diaries.diary_id", ondelete="CASCADE"), nullable=False, unique=True
    )
    emotion: Mapped[str] = mapped_column(String(20), nullable=False)
    emotion_rate: Mapped[int] = mapped_column(SmallInteger, nullable=False)  # 1~10 (0019부터. 이전 일기는 1~5 기준)
    keywords: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False, server_default="{}")
    analyzed_data: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default="{}")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
