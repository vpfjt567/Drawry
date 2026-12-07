"""weekly_comics: 한 주의 일기를 모아 만든 만화. weekly_comics_diaries로 어떤 일기가 들어갔는지 연결한다."""
import uuid
from datetime import date, datetime

from sqlalchemy import Boolean, CheckConstraint, Date, DateTime, ForeignKey, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base


class WeeklyComic(Base):
    __tablename__ = "weekly_comics"
    __table_args__ = (
        UniqueConstraint("user_id", "start_date", name="uq_weekly_comics_user_start"),
        CheckConstraint("status IN ('pending', 'processing', 'done', 'failed')", name="ck_weekly_comics_status"),
        CheckConstraint("start_date <= end_date", name="ck_weekly_comics_period"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str | None] = mapped_column(String(100), nullable=True)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    img_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    visibility: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    # 그림 생성 상태 (diaries.image_status와 같은 방식)
    status: Mapped[str] = mapped_column(String(12), nullable=False, default="pending", server_default="pending")
    error_code: Mapped[str | None] = mapped_column(String(40), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class WeeklyComicDiary(Base):
    """weekly_comics_diaries: 주간 만화에 들어간 일기 (연결 테이블)."""

    __tablename__ = "weekly_comics_diaries"

    comic_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("weekly_comics.id", ondelete="CASCADE"), primary_key=True
    )
    diary_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("diaries.id", ondelete="CASCADE"), primary_key=True
    )
