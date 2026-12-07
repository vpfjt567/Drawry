"""diaries 테이블: 사용자가 쓴 일기 원문. AI가 원문을 수정하지 않는다 (분석 결과는 별도 테이블에 저장 예정)."""
import uuid
from datetime import date, datetime

from sqlalchemy import Date, DateTime, ForeignKey, Index, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base


class Diary(Base):
    __tablename__ = "diaries"
    __table_args__ = (
        # 하루 1개: 같은 사용자가 같은 날짜에 두 번 쓸 수 없다
        UniqueConstraint("user_id", "diary_date", name="uq_diaries_user_date"),
        Index("ix_diaries_user_date", "user_id", "diary_date"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    diary_date: Mapped[date] = mapped_column(Date, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)  # 사용자가 쓴 원문 그대로
    theme: Mapped[str | None] = mapped_column(String(10), nullable=True)  # 그림 테마 (크레파스 등)
    visibility: Mapped[str] = mapped_column(String(10), nullable=False, default="private", server_default="private")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
