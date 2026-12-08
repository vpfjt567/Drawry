"""Chat generation and persistence for per-user conversations."""
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.core.common import SYSTEM_ROLE, client, model
from backend.app.core.errors import AppError
from backend.app.models.chat import ChatLog, ChatMessage
from backend.app.schemas.chat import (
    ChatHistoryResponse,
    ChatMessageResponse,
    ChatRequest,
    ChatResponse,
)

CONTEXT_MESSAGE_LIMIT = 30
HISTORY_MESSAGE_LIMIT = 100


def get_latest_chat_history(db: Session, user_id: uuid.UUID) -> ChatHistoryResponse:
    """Return the most recently active conversation for the user, if any."""
    latest_conversation_id = db.scalar(
        select(ChatMessage.conversation_id)
        .join(ChatLog, ChatLog.id == ChatMessage.conversation_id)
        .where(ChatLog.user_id == user_id)
        .group_by(ChatMessage.conversation_id)
        .order_by(func.max(ChatMessage.created_at).desc())
        .limit(1)
    )
    if latest_conversation_id is None:
        return ChatHistoryResponse(conversation_id=None, messages=[])

    recent_messages = list(
        db.scalars(
            select(ChatMessage)
            .where(ChatMessage.conversation_id == latest_conversation_id)
            .order_by(ChatMessage.created_at.desc(), ChatMessage.id.desc())
            .limit(HISTORY_MESSAGE_LIMIT)
        ).all()
    )
    recent_messages.reverse()
    return ChatHistoryResponse(
        conversation_id=latest_conversation_id,
        messages=[
            ChatMessageResponse(
                message_id=message.id,
                role=message.role,
                content=message.content,
                created_at=message.created_at,
            )
            for message in recent_messages
        ],
    )


def create_chat_response(
    db: Session,
    user_id: uuid.UUID,
    request: ChatRequest,
) -> ChatResponse:
    content = request.content.strip()
    if not content:
        raise ValueError("메시지를 입력해 주세요.")

    if request.conversation_id is None:
        conversation = ChatLog(user_id=user_id)
        db.add(conversation)
        db.flush()
    else:
        conversation = db.scalar(
            select(ChatLog).where(
                ChatLog.id == request.conversation_id,
                ChatLog.user_id == user_id,
            )
        )
        if conversation is None:
            raise AppError("CHAT_NOT_FOUND", "대화를 찾을 수 없습니다.", status_code=404)

    user_message = ChatMessage(conversation_id=conversation.id, role="user", content=content)
    db.add(user_message)
    db.flush()

    context_messages = list(
        db.scalars(
            select(ChatMessage)
            .where(ChatMessage.conversation_id == conversation.id)
            .order_by(ChatMessage.created_at.desc(), ChatMessage.id.desc())
            .limit(CONTEXT_MESSAGE_LIMIT)
        ).all()
    )
    context_messages.reverse()
    input_messages = [
        {"role": "system", "content": SYSTEM_ROLE},
        *[
            {"role": message.role, "content": message.content}
            for message in context_messages
        ],
    ]

    response = client.chat.completions.create(
        model=model.basic,
        messages=input_messages,
        max_tokens=500,
    )
    reply = response.choices[0].message.content
    if not reply:
        raise ValueError("챗봇 응답이 비어 있습니다.")

    db.add(ChatMessage(conversation_id=conversation.id, role="assistant", content=reply))
    db.commit()
    return ChatResponse(conversation_id=conversation.id, reply=reply)
