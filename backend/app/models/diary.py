"""diaries 테이블: 사용자가 쓴 일기 원문 + 그림 생성 상태.
원문(content)은 AI가 수정하지 않는다. AI 분석 결과는 diary_analyses에 따로 저장한다.
"""
import uuid
from datetime import date, datetime

from sqlalchemy import (
    Boolean, CheckConstraint, Date, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint, func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base

IMAGE_STATUSES = ("pending", "processing", "done", "failed")


class Diary(Base):
    __tablename__ = "diaries"
    __table_args__ = (
        # 하루 1개: 같은 사용자가 같은 날짜에 두 번 쓸 수 없다
        UniqueConstraint("user_id", "diary_date", name="uq_diaries_user_date"),
        Index("ix_diaries_user_date", "user_id", "diary_date"),
        CheckConstraint(
            "image_status IN ('pending', 'processing', 'done', 'failed')", name="ck_diaries_image_status"
        ),
        # processing에 오래 멈춘 그림 작업을 찾을 때 사용
        Index("ix_diaries_image_status", "image_status", "image_started_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    diary_date: Mapped[date] = mapped_column(Date, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)  # 사용자가 쓴 원문 그대로
    visibility: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")  # 게시 여부
    theme_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("themes.theme_id", ondelete="SET NULL"), nullable=True
    )

    # --- 그림 (비동기 생성) ---
    img_url: Mapped[str | None] = mapped_column(Text, nullable=True)  # Storage 경로 (done일 때만)
    image_status: Mapped[str] = mapped_column(
        String(12), nullable=False, default="pending", server_default="pending"
    )
    image_error: Mapped[str | None] = mapped_column(String(40), nullable=True)  # failed일 때 원인 코드
    image_started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # 사용자가 일기를 고칠 때만 서비스 코드에서 갱신한다 (그림 상태 변경으로는 바뀌지 않게 onupdate를 두지 않음)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
