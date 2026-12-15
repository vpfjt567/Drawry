"""챗봇 대화 기록. chat_logs(대화방) 1 : N chat_messages(메시지)."""
import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base


class ChatLog(Base):
    """chat_logs: 대화방. id가 UML의 conversation_id."""

    __tablename__ = "chat_logs"
    __table_args__ = (Index("ix_chat_logs_user", "user_id", "created_at"),)

    id: Mapped[uuid.UUID] = mapped_column("conversation_id", UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ChatMessage(Base):
    __tablename__ = "chat_messages"
    __table_args__ = (
        CheckConstraint("role IN ('user', 'assistant')", name="ck_chat_messages_role"),
        Index("ix_chat_messages_conversation", "conversation_id", "created_at"),
        UniqueConstraint("conversation_id", "sequence", name="uq_chat_messages_conversation_sequence"),
    )

    id: Mapped[uuid.UUID] = mapped_column("message_id", UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    # UML에는 PK로 표시돼 있었지만, 대화방 하나에 메시지가 여러 개이므로 FK가 맞다
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("chat_logs.conversation_id", ondelete="CASCADE"), nullable=False
    )
    sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    role: Mapped[str] = mapped_column(String(10), nullable=False)  # user / assistant
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
