#채팅 서비스 및 챗봇 규칙 생성
import uuid
from datetime import datetime
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.core.common import SYSTEM_ROLE, client, model
from backend.app.core.errors import AppError
from backend.app.models.chat import ChatLog, ChatMessage
from backend.app.models.diary import Diary
from backend.app.schemas.chat import (
    ChatHistoryResponse,
    ChatMessageResponse,
    ChatRequest,
    ChatResponse,
)
from backend.app.services.diary_search_service import search_diaries

CONTEXT_MESSAGE_LIMIT = 30
HISTORY_MESSAGE_LIMIT = 100
KST = ZoneInfo("Asia/Seoul")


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

    #챗봇 일기 검색 기능
    diary_matches = search_diaries(db, user_id, content)

    # 날짜별 일기 작성 여부를 확인해, 사용자가 과거 일을 회상할 때
    # 해당 날짜에 기록이 없으면 일기 작성 의사를 물을 수 있게 전달한다.
    diary_dates = db.scalars(
        select(Diary.diary_date)
        .where(Diary.user_id == user_id)
        .order_by(Diary.diary_date.desc())
    ).all()
    diary_dates_text = ", ".join(day.isoformat() for day in diary_dates) or "없음"

    system_content = (
        f"{SYSTEM_ROLE}\n\n"
        f"오늘 날짜(한국 시간): {datetime.now(KST).date().isoformat()}\n"
        f"현재 사용자가 일기를 작성한 날짜: {diary_dates_text}\n"
        "사용자가 본인의 실제 과거 경험을 이야기하거나 chat_messages에 저장된 앞선 대화에서 "
        "특정 날짜의 일을 회상할 때, 날짜가 현재 날짜와 대화 맥락으로 분명하게 판단되면 위 일기 날짜 목록을 확인하세요. "
        "그 날짜가 목록에 없으면 먼저 사용자의 이야기에 자연스럽게 답한 뒤, 해당 날짜의 일기를 작성할지 물어보세요. "
        "그 날짜에 이미 일기가 있으면 중복 작성을 권하지 마세요. 날짜를 판단할 수 없거나 가정·창작·일반적인 이야기는 일기 작성을 권하지 마세요. "
        "사용자가 작성하겠다고 해도 실제 페이지 이동이나 저장을 했다고 말하지 말고, 작성할지 묻는 데 그치세요."
    )
    if diary_matches:
        diary_context = "\n\n".join(
            (
                f"기록 {index} (날짜: {record['diary_date']}, 제목: {record.get('title') or '제목 없음'})\n"
                f"감정: {record.get('emotion') or '미분석'} / 강도: {record.get('emotion_rate') or '미분석'}\n"
                f"키워드: {', '.join(record.get('keywords') or []) or '없음'}\n"
                f"요약: {record.get('ai_summaries') or '없음'}\n"
                f"AI 코멘트: {record.get('ai_review') or '없음'}\n"
                f"검색 거리: {record['distance']:.3f}"
            )
            for index, record in enumerate(diary_matches, start=1)
        )
        system_content += (
            "\n\n아래는 현재 사용자 본인의 일기에서 의미상 가까운 검색 결과 후보입니다. "
            "사용자가 과거 일기나 기록을 묻는 경우에만 참고하고, 질문과 무관한 결과는 무시하세요. "
            "기록에 없는 날짜, 감정, 사건을 추측해서 만들지 마세요. "
            "일기 내용이 없는 날짜를 사용자가 물어보면 그 날에 무슨 일이 있었는지 물어봐주세요."
            "사용자가 일기 검색을 요청했는데 결과가 맞지 않거나 충분하지 않으면 찾지 못했다고 솔직히 말하세요.\n\n"
            f"{diary_context}"
        )

    input_messages = [
        {"role": "system", "content": system_content},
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
