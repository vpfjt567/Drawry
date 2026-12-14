"""diaries 테이블: 사용자가 쓴 일기 원문과 그림 URL.
원문(content)은 AI가 수정하지 않는다. AI 분석 결과는 diaries_ai_analysis에 따로 저장한다.
"""
import uuid
from datetime import date, datetime

from sqlalchemy import (
    Boolean, CheckConstraint, Date, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint, func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.core.database import Base
from backend.app.models.font import Font

class Diary(Base):
    __tablename__ = "diaries"
    __table_args__ = (
        CheckConstraint("status IN ('draft', 'completed')", name="ck_diaries_status"),
        # 하루 1개: 같은 사용자가 같은 날짜에 두 번 쓸 수 없다
        UniqueConstraint("user_id", "date", name="uq_diaries_user_date"),
        Index("ix_diaries_user_date", "user_id", "date"),
    )

    id: Mapped[uuid.UUID] = mapped_column("diary_id", UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str | None] = mapped_column(String, nullable=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)  # 사용자가 쓴 원문 그대로
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="completed", server_default="completed")
    font_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("fonts.font_id", ondelete="SET NULL"), nullable=True
    )
    font: Mapped[Font | None] = relationship(lazy="joined")
    visibility: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="false")  # 게시 여부

    img_url: Mapped[str | None] = mapped_column(Text, nullable=True)  # Storage 경로 (done일 때만)
    diary_date: Mapped[date] = mapped_column("date", Date, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # 사용자가 일기를 고칠 때만 서비스 코드에서 갱신한다 (그림 상태 변경으로는 바뀌지 않게 onupdate를 두지 않음)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    @property
    def font_family(self) -> str | None:
        return self.font.font_family if self.font is not None else None
