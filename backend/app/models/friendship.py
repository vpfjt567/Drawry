"""friendships: 친구 요청/관계. requester가 addressee에게 요청 -> accepted면 친구.
DB 컬럼 이름은 UML 기준 request_id / address_id (0007, 0011). 코드에서는 requester_id / addressee_id로 쓴다.
같은 두 사람 사이에는 방향과 상관없이 한 행만 허용한다 (마이그레이션의 uq_friendships_pair 인덱스).
"""
import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base


class Friendship(Base):
    __tablename__ = "friendships"
    __table_args__ = (
        CheckConstraint("request_id <> address_id", name="ck_friendships_not_self"),
        CheckConstraint("status IN ('pending', 'accepted')", name="ck_friendships_status"),
        Index("ix_friendships_addressee", "address_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column("friendship_id", UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    requester_id: Mapped[uuid.UUID] = mapped_column(
        "request_id",
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    addressee_id: Mapped[uuid.UUID] = mapped_column(
        "address_id",
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(10), nullable=False, default="pending", server_default="pending")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
