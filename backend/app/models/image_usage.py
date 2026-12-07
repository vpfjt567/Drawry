"""image_generation_usage: 사용자별 하루 그림 생성 횟수 (비용 관리). 실제 생성을 시작할 때 +1."""
import uuid
from datetime import date

from sqlalchemy import Date, ForeignKey, Integer
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base


class ImageGenerationUsage(Base):
    __tablename__ = "image_generation_usage"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    usage_date: Mapped[date] = mapped_column(Date, primary_key=True)  # 한국 시간 기준 날짜
    count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
