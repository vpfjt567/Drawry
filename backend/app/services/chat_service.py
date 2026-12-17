#채팅 서비스 및 챗봇 규칙 생성
import re
import uuid
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.app.core.common import SYSTEM_ROLE, client, model
from backend.app.core.errors import AppError
from backend.app.models.chat import ChatLog, ChatMessage
from backend.app.models.diary import Diary
from backend.app.schemas.chat import (
    ChatAction,
    ChatHistoryResponse,
    ChatMessageResponse,
    ChatRequest,
    ChatResponse,
)
from backend.app.services.diary_search_service import (
    detect_emotion_search,
    is_diary_lookup,
    search_diaries,
    search_diaries_by_emotion,
)

CONTEXT_MESSAGE_LIMIT = 30
HISTORY_MESSAGE_LIMIT = 100
KST = ZoneInfo("Asia/Seoul")
_BOLD_DATE_PATTERN = re.compile(
    r"\*\*(\d{4}년\s*\d{1,2}월\s*\d{1,2}일|\d{1,2}월\s*\d{1,2}일|\d{4}-\d{2}-\d{2})\*\*"
)
_PLAIN_DATE_PATTERN = re.compile(
    r"(?<![\w*])(\d{4}년\s*\d{1,2}월\s*\d{1,2}일|\d{1,2}월\s*\d{1,2}일|\d{4}-\d{2}-\d{2})(?![\w*])"
)
_DRAFT_DATE_HEADER_PATTERN = re.compile(
    r"(?m)^(\s*---+\s*\n)(?:\*\*)?(\d{4}년\s*\d{1,2}월\s*\d{1,2}일|\d{4}-\d{2}-\d{2})(?:\*\*)?[ \t]*(?=\r?\n)"
)
DIARY_OFFER_PATTERN = re.compile(
    r"(?:일기|기록).{0,24}(?:작성|쓰|써|적|남기|남겨).{0,24}(?:할래|해볼|해보|까요|볼까|볼래|원해|어때)"
    r"|(?:써|적어|남겨).{0,16}(?:볼까|볼래|볼까요|보는 건 어때|보는 게 어때)"
)
DIARY_WRITE_REQUEST_PATTERN = re.compile(
    r"(?:일기|기록).{0,16}(?:쓰고\s*싶|작성하고\s*싶|쓰려|작성하려|적고\s*싶|남기고\s*싶|써줘|작성해줘|적어줘|남겨줘|작성해볼래|써볼래|기록해줘|(?:써|쓰|작성|적|남기).{0,8}(?:보고\s*싶|보려|볼래|볼까|해볼래|해볼까|할래|할까|가능|수\s*있))"
)
FUTURE_DATE_PATTERN = re.compile(r"내일|모레|다음\s*(?:주|달)|미래(?:의)?\s*(?:일기|기록)")
DIARY_DRAFT_BLOCK_PATTERN = re.compile(r"(?ms)^\s*---+\s*\n(.*?)^\s*---+\s*$")
MIN_DIARY_DRAFT_CHARS = 100
MIN_DIARY_DRAFT_SENTENCES = 3
AFFIRMATIVE_PATTERN = re.compile(
    r"^(?:응|응응|어|ㅇㅇ|ㅇㅋ|ㅇㅋㅇㅋ|네|그래|좋아|좋지|그럴게|쓸게|작성할게|부탁해|해줘|해볼게)[.!?~\s]*$"
)


def _parse_event_date(value: str, today: date, *, prefer_future: bool = False) -> date | None:
    """Parse explicit Korean/ISO dates and common relative-day phrases."""
    relative_days = (("내일모레", -2), ("모레", -2), ("내일", -1), ("그저께", 2), ("그제", 2), ("어제", 1), ("오늘", 0))
    for phrase, days_ago in relative_days:
        if phrase in value:
            return today - timedelta(days=days_ago)

    days_ago = re.search(r"(\d{1,3})일\s*전", value)
    if days_ago:
        return today - timedelta(days=int(days_ago.group(1)))

    year_match = re.search(r"(?<!\d)(\d{4})\s*(?:년|[-/.])\s*(\d{1,2})\s*(?:월|[-/.])\s*(\d{1,2})\s*일?", value)
    if year_match:
        year, month, day = map(int, year_match.groups())
        try:
            return date(year, month, day)
        except ValueError:
            return None

    month_day_match = re.search(r"(?<!\d)(\d{1,2})\s*월\s*(\d{1,2})\s*일", value)
    if not month_day_match:
        month_day_match = re.search(r"(?<!\d)(\d{1,2})[./](\d{1,2})(?!\d)", value)
    if month_day_match:
        month, day = map(int, month_day_match.groups())
        try:
            candidate = date(today.year, month, day)
        except ValueError:
            return None
        # Ambiguous month/day references usually mean the most recent past date.
        # For an explicit diary-writing request, preserve an upcoming date so it can be rejected.
        if candidate > today and not prefer_future:
            try:
                candidate = date(today.year - 1, month, day)
            except ValueError:
                return None
        return candidate
    return None


def _conversation_event_date(messages, today: date) -> date | None:
    for message in reversed(messages):
        if message.role != "user":
            continue
        parsed = _parse_event_date(message.content, today, prefer_future=True)
        if parsed:
            return parsed
    return None


def _has_diary_draft(reply: str) -> bool:
    match = DIARY_DRAFT_BLOCK_PATTERN.search(reply)
    if not match:
        return False

    draft_content = re.sub(
        r"(?m)^\s*(?:\*\*|__)?\s*\d{4}년\s*\d{1,2}월\s*\d{1,2}일\s*(?:\*\*|__)?\s*$",
        "",
        match.group(1),
    )
    title_match = re.search(r"(?m)^\s*제목\s*[:：]\s*(.*?)\s*$", draft_content)
    content_match = re.search(r"(?m)^\s*내용\s*[:：]\s*", draft_content)
    if not title_match or not title_match.group(1) or not content_match:
        return False
    draft_content = draft_content[content_match.end():].strip()
    sentence_count = len(re.findall(r"[.!?。！？]", draft_content))
    return (
        len(draft_content) >= MIN_DIARY_DRAFT_CHARS
        and sentence_count >= MIN_DIARY_DRAFT_SENTENCES
    )


def get_latest_chat_history(db: Session, user_id: uuid.UUID) -> ChatHistoryResponse:
    """Return the most recently active conversation for the user, if any."""
    latest_conversation_id = db.scalar(
        select(ChatMessage.conversation_id)
        .join(ChatLog, ChatLog.id == ChatMessage.conversation_id)
        .where(ChatLog.user_id == user_id)
        .group_by(ChatMessage.conversation_id)
        .order_by(func.max(ChatMessage.created_at).desc(), ChatMessage.conversation_id.desc())
        .limit(1)
    )
    if latest_conversation_id is None:
        return ChatHistoryResponse(conversation_id=None, messages=[])

    recent_messages = list(
        db.scalars(
            select(ChatMessage)
            .where(ChatMessage.conversation_id == latest_conversation_id)
            .order_by(ChatMessage.sequence.desc())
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


def _single_referenced_diary(reply: str, records: list[dict]) -> dict | None:
    if len(records) == 1:
        return records[0]

    referenced = []
    for record in records:
        diary_date = record["diary_date"]
        date_labels = {
            diary_date.isoformat(),
            f"{diary_date.year}년 {diary_date.month}월 {diary_date.day}일",
            f"{diary_date.month}월 {diary_date.day}일",
        }
        title = (record.get("title") or "").strip()
        if any(label in reply for label in date_labels) or (
            len(title) >= 2 and title in reply
        ):
            referenced.append(record)

    unique_records = {record["diary_id"]: record for record in referenced}
    return next(iter(unique_records.values())) if len(unique_records) == 1 else None


def _normalize_chat_date_format(reply: str) -> str:
    """Keep ordinary dates plain while preserving the bold date heading on diary drafts."""
    def normalize_date(value: str) -> str:
        iso_date = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", value)
        if iso_date:
            value = f"{int(iso_date.group(2))}월 {int(iso_date.group(3))}일"
        else:
            korean_date = re.fullmatch(r"\d{4}년\s*(\d{1,2}월\s*\d{1,2}일)", value)
            if korean_date:
                value = korean_date.group(1)
        return value

    draft_header = None

    def preserve_draft_header(match: re.Match[str]) -> str:
        nonlocal draft_header
        value = match.group(2)
        iso_date = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", value)
        if iso_date:
            value = f"{iso_date.group(1)}년 {int(iso_date.group(2))}월 {int(iso_date.group(3))}일"
        else:
            korean_date = re.fullmatch(r"(\d{4})년\s*(\d{1,2})월\s*(\d{1,2})일", value)
            if korean_date:
                value = f"{korean_date.group(1)}년 {int(korean_date.group(2))}월 {int(korean_date.group(3))}일"
        draft_header = f"{match.group(1)}**{value}**"
        return "\x00DRAFT_DATE_HEADER\x00"

    reply = _DRAFT_DATE_HEADER_PATTERN.sub(preserve_draft_header, reply, count=1)
    reply = _BOLD_DATE_PATTERN.sub(lambda match: normalize_date(match.group(1)), reply)
    reply = _PLAIN_DATE_PATTERN.sub(lambda match: normalize_date(match.group(1)), reply)
    return reply.replace("\x00DRAFT_DATE_HEADER\x00", draft_header or "")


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
            ).with_for_update()
        )
        if conversation is None:
            raise AppError("CHAT_NOT_FOUND", "대화를 찾을 수 없습니다.", status_code=404)

    next_sequence = (
        db.scalar(
            select(func.coalesce(func.max(ChatMessage.sequence), 0) + 1).where(
                ChatMessage.conversation_id == conversation.id
            )
        )
        or 1
    )
    user_message = ChatMessage(
        conversation_id=conversation.id,
        sequence=next_sequence,
        role="user",
        content=content,
    )
    db.add(user_message)
    db.flush()

    context_messages = list(
        db.scalars(
            select(ChatMessage)
            .where(ChatMessage.conversation_id == conversation.id)
            .order_by(ChatMessage.sequence.desc())
            .limit(CONTEXT_MESSAGE_LIMIT)
        ).all()
    )
    context_messages.reverse()

    today_kst = datetime.now(KST).date()
    previous_messages = context_messages[:-1]
    prior_assistant = next(
        (message for message in reversed(previous_messages) if message.role == "assistant"),
        None,
    )
    affirmative_to_offer = bool(
        prior_assistant
        and DIARY_OFFER_PATTERN.search(prior_assistant.content)
        and AFFIRMATIVE_PATTERN.match(content.lower())
    )
    direct_write_request = bool(DIARY_WRITE_REQUEST_PATTERN.search(content))
    current_message_date = _parse_event_date(
        content,
        today_kst,
        prefer_future=bool(direct_write_request or DIARY_OFFER_PATTERN.search(content)),
    )
    prior_diary_request_date = None
    for message in reversed(previous_messages[-10:]):
        if message.role == "user" and DIARY_WRITE_REQUEST_PATTERN.search(message.content):
            prior_diary_request_date = _parse_event_date(
                message.content, today_kst, prefer_future=True
            )
            if prior_diary_request_date:
                break
    refers_to_prior_event = any(
        phrase in content for phrase in ("그날", "그 날짜", "이날", "저 날짜", "아까 말한", "방금 말한")
    )
    event_date = current_message_date or prior_diary_request_date
    if event_date is None and (affirmative_to_offer or (direct_write_request and refers_to_prior_event)):
        event_date = _conversation_event_date(context_messages[:-1], today_kst)

    requests_future_diary = bool(
        direct_write_request
        or affirmative_to_offer
        or DIARY_OFFER_PATTERN.search(content)
    ) and bool(
        (event_date and event_date > today_kst)
        or FUTURE_DATE_PATTERN.search(content)
    )
    if requests_future_diary:
        target_date = (
            f"{event_date.year}년 {event_date.month}월 {event_date.day}일"
            if event_date
            else "그 날짜"
        )
        reply = (
            f"{target_date}은 아직 지나지 않은 날이라 일기를 미리 작성할 수 없어. "
            "그날이 지난 뒤 실제 있었던 일을 들려주면 함께 일기로 정리해줄게."
        )
        db.add(ChatMessage(
            conversation_id=conversation.id,
            sequence=next_sequence + 1,
            role="assistant",
            content=reply,
        ))
        db.commit()
        return ChatResponse(conversation_id=conversation.id, reply=reply, actions=[])

    existing_event_diary = None
    if event_date:
        existing_event_diary = db.scalar(
            select(Diary).where(
                Diary.user_id == user_id,
                Diary.diary_date == event_date,
                Diary.status == "completed",
            )
        )

    # 날짜가 명시된 일기 조회는 임베딩 검색보다 정확한 날짜 조회를 우선한다.
    # 이렇게 해야 임베딩이 없거나 의미 검색 순위가 낮은 일기도 날짜로 찾을 수 있다.
    date_diary_lookup = bool(event_date and is_diary_lookup(content))
    date_diary = existing_event_diary if date_diary_lookup else None

    # 감정 기반으로 날짜를 묻는 질문은 구조화된 감정/강도 컬럼으로 조회한다.
    emotion_search = detect_emotion_search(content)
    emotion_matches = []
    if date_diary is not None:
        diary_matches = [{
            "diary_id": date_diary.id,
            "diary_date": date_diary.diary_date,
            "title": date_diary.title,
            "content": date_diary.content,
            "emotion": None,
            "emotion_rate": None,
            "keywords": [],
            "ai_summaries": None,
            "ai_review": None,
            "distance": 0.0,
        }]
        emotion_search = None
    elif date_diary_lookup:
        # 요청한 날짜에 일기가 없으면 다른 날짜의 의미상 유사한 일기를 섞어 답하지 않는다.
        diary_matches = []
        emotion_search = None
    elif emotion_search:
        emotion, strongest_only = emotion_search
        emotion_matches = search_diaries_by_emotion(
            db, user_id, emotion, strongest_only=strongest_only
        )
        diary_matches = []
    else:
        # 그 외 일기 검색은 요약/코멘트 임베딩으로 의미 검색한다.
        diary_matches = search_diaries(db, user_id, content)

    # 날짜별 일기 작성 여부를 확인해, 사용자가 과거 일을 회상할 때
    # 해당 날짜에 기록이 없으면 일기 작성 의사를 물을 수 있게 전달한다.
    diary_dates = db.scalars(
        select(Diary.diary_date)
        .where(Diary.user_id == user_id, Diary.status == "completed")
        .order_by(Diary.diary_date.desc())
    ).all()
    diary_dates_text = ", ".join(day.isoformat() for day in diary_dates) or "없음"

    system_content = (
        f"{SYSTEM_ROLE}\n\n"
        f"오늘 날짜(한국 시간): {today_kst.isoformat()}\n"
        f"현재 사용자가 일기를 작성한 날짜: {diary_dates_text}\n"
        "사용자의 경험을 들을 때는 먼저 짧고 자연스럽게 공감하고, 대화의 흐름을 이어가세요. "\
        "전문가 상담처럼 원인이나 건강 정보를 길게 설명하거나, 대화를 이어가려고 질문을 습관적으로 덧붙이지 마세요. "\
        "조언은 상황에 맞을 때 간결하게 전하세요. 질문은 꼭 필요한 경우에만 한 번에 하나씩 하고, 이미 답을 들은 내용은 반복해서 묻지 마세요. "\
        "사용자가 '모르겠다'고 답하면 더 캐묻지 말고 그 답을 받아들이세요. "\
        "사용자가 본인의 실제 경험을 이야기하거나 chat_messages에 저장된 앞선 대화에서 특정 날짜의 일을 회상할 때, 날짜가 현재 날짜와 대화 맥락으로 분명하게 판단되면 위 일기 날짜 목록을 확인하세요. "\
        "날짜를 확실히 판단할 수 없으면 임의로 정하지 말고 확인하세요. "\
        "사용자가 일기를 요청하거나, 한 날짜의 구체적인 경험과 자신의 생각 또는 감정을 충분히 공유해 일기 제안이 자연스러운 경우 초안을 작성하세요. "\
        "사용자가 하루에 대해 이야기하며 생각이나 감정도 표현했다면, '기억에 남는 순간'을 별도로 묻지 말고 지금까지 공유한 내용만으로 초안이 충분한지 판단하세요. "\
        "단순한 근황이나 짧은 사건 하나만으로 내용이 부족한 경우에는 초안을 제안하지 말고, 꼭 필요한 내용만 한 번에 하나씩 질문하세요. "\
        "사용자가 이미 답한 내용이나 초안 작성에 필요하지 않은 세부 사항은 다시 묻지 마세요. "\
        "초안에는 사용자가 직접 말한 사실, 생각, 감정만 담으세요. 원인이나 감정을 추측해 보태거나, 분량을 채우려고 사실을 지어내지 마세요. "\
        "사용자가 말한 경험이 충분하면 추가 질문 없이 초안을 작성하고, 같은 답변에서 작성 의사를 물어보세요. "\
        "그 날짜에 이미 일기가 있으면 중복 작성을 권하지 마세요. 가정·창작·일반적인 이야기이거나 날짜를 판단할 수 없는 경우에는 일기 작성을 권하지 마세요. "\
        "일기 초안은 반드시 다음 형식으로 작성하세요: 구분선(---) 한 줄, 다음 줄에 **YYYY년 M월 D일**, 다음 줄에 '제목: 짧은 제목', 다음 줄에 '내용: 일기 본문' 형식으로 내용 라벨과 본문을 같은 줄에서 바로 이어 쓰고, 마지막에 구분선(---) 한 줄. "\
        "제목은 핵심 장면을 담아 30자 이내로 쓰세요. 내용은 3문장 이상 100자 이상으로 작성하되, 사실을 지어내지 마세요. "\
        "일기 작성을 권할 때는 '그날의 일기를 작성해볼래?'처럼 작성 의사가 분명한 질문으로 말하세요. "\
        "사용자가 작성하겠다고 해도 실제 페이지 이동이나 저장을 했다고 말하지 마세요. "\
        "일기 검색 결과의 날짜를 답할 때는 '12월 17일에는 산책을 다녀왔네.'처럼 연도 없이 월·일을 문장 첫머리에 두고, 날짜 뒤에 기록된 사건을 자연스럽게 이어 설명하세요. 날짜를 굵게 표시하거나 별표로 감싸지 마세요. "\
        "감정별 검색 결과가 제공되면 그 결과의 날짜, 감정 강도, 요약만 근거로 답하세요. "\
        "특정 한 일기를 소개할 때는 버튼 연결을 위해 해당 일기의 날짜를 답변에 명시하세요. "\
        "감정만 물으면 해당 감정의 일기를 여러 건 함께 알려주고, 가장 또는 제일 강했던 날을 물으면 최고 강도 일기만 알려주세요. "\
        "최고 강도가 같은 일기가 여러 건이면 동점인 날짜를 모두 알려주세요. 결과가 없으면 해당 감정으로 분석된 일기가 없다고 말하세요."
    )
    if event_date:
        system_content += (
            f"\n\n현재 대화에서 확인한 이야기 날짜: {event_date.isoformat()}. "
            + (
                "이 날짜에는 이미 일기가 작성되어 있어요. 사용자가 그날 일기를 쓰려 하면 중복 작성 대신 이미 작성된 일기라고 말하고 확인을 안내하세요."
                if existing_event_diary
                else "이 날짜에는 아직 일기가 없어요. 사용자가 작성 의사를 보이면 이 날짜로 작성하도록 안내하세요."
            )
        )
        if prior_diary_request_date or direct_write_request:
            system_content += (
                f" 사용자가 요청한 일기 날짜는 {event_date.isoformat()}이야. "
                "초안을 작성할 때 다른 날짜로 바꾸지 말고 이 날짜를 그대로 사용하세요."
            )
    if date_diary_lookup:
        if date_diary is not None:
            system_content += (
                f"\n\n날짜 지정 조회 결과: {event_date.isoformat()} 일기가 존재합니다. "
                "아래에 제공된 해당 일기의 원문을 바탕으로 답변하고, 다른 날짜의 일기로 대체하지 마세요."
            )
        else:
            system_content += (
                f"\n\n날짜 지정 조회 결과: {event_date.isoformat()}에는 완료된 일기가 없습니다. "
                "다른 날짜의 유사한 일기를 대신 제시하지 마세요."
            )
    if emotion_search:
        emotion, strongest_only = emotion_search
        if emotion_matches:
            emotion_context = "\n\n".join(
                f"날짜: {record['diary_date']} / 감정: {record['emotion']} / 강도: {record['emotion_rate']}\n"
                f"제목: {record.get('title') or '제목 없음'} / 요약: {record.get('ai_summaries') or '없음'}"
                for record in emotion_matches
            )
        else:
            emotion_context = "해당 감정에 맞는 일기 분석 결과가 없습니다."
        system_content += (
            f"\n\n감정 검색 의도: {emotion} / 최고 강도만 조회: {strongest_only}\n"
            f"감정 검색 결과 ({len(emotion_matches)}건):\n{emotion_context}"
        )
    if diary_matches:
        diary_context = "\n\n".join(
            (
                f"기록 {index} (날짜: {record['diary_date']}, 제목: {record.get('title') or '제목 없음'})\n"
                f"감정: {record.get('emotion') or '미분석'} / 강도: {record.get('emotion_rate') or '미분석'}\n"
                f"키워드: {', '.join(record.get('keywords') or []) or '없음'}\n"
                f"요약: {record.get('ai_summaries') or '없음'}\n"
                f"원문: {record.get('content') or '검색 결과에 원문 없음'}\n"
                f"AI 코멘트: {record.get('ai_review') or '없음'}\n"
                f"검색 거리: {record['distance']:.3f}"
            )
            for index, record in enumerate(diary_matches, start=1)
        )
        system_content += (
            "\n\n아래는 현재 사용자 본인의 일기에서 의미상 가까운 검색 결과 후보입니다. "
            "사용자가 과거 일기나 기록을 묻는 경우에만 참고하고, 질문과 무관한 결과는 무시하세요. "
            "날짜가 명시된 일기 조회 결과는 해당 날짜의 실제 일기이므로 우선해서 답변하세요. 원문이 제공되면 원문에 있는 내용만 설명하세요. "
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
        max_completion_tokens=1000,
    )
    reply = response.choices[0].message.content
    if not reply:
        raise ValueError("챗봇 응답이 비어 있습니다.")

    # 모델이 대화 문맥에서 날짜를 추론해 답변/작성 제안에 명시했으면 그 날짜도 액션에 사용한다.
    if event_date is None and DIARY_OFFER_PATTERN.search(reply):
        event_date = _parse_event_date(reply, today_kst, prefer_future=True)
        if event_date:
            existing_event_diary = db.scalar(
                select(Diary).where(
                    Diary.user_id == user_id,
                    Diary.diary_date == event_date,
                    Diary.status == "completed",
                )
            )

    has_draft_block = bool(DIARY_DRAFT_BLOCK_PATTERN.search(reply))
    is_diary_draft = _has_diary_draft(reply)
    if (
        not existing_event_diary
        and not is_diary_draft
        and (has_draft_block or DIARY_OFFER_PATTERN.search(reply))
    ):
        reply = (
            "그날의 모습을 일기에 잘 담고 싶어서 조금 더 물어볼게. "
            "그날 있었던 일 중 가장 기억에 남는 순간은 뭐였어?"
        )

    wants_diary_action = bool(
        is_diary_draft
        and (
            direct_write_request
            or affirmative_to_offer
            or DIARY_OFFER_PATTERN.search(reply)
            or prior_diary_request_date
        )
    )
    actions: list[ChatAction] = []
    matching_diaries = emotion_matches if emotion_search else diary_matches
    selected_diary = (
        matching_diaries[0]
        if date_diary is not None
        else _single_referenced_diary(reply, matching_diaries)
    )
    if wants_diary_action and existing_event_diary:
        if not re.search(r"이미.{0,12}(?:일기|작성)|(?:일기|작성).{0,12}이미", reply):
            reply += (
                f"\n\n{event_date.month}월 {event_date.day}일에는 이미 일기가 작성되어 있어. "
                "아래 버튼으로 확인해봐."
            )
        actions.append(
            ChatAction(
                type="open_diary",
                label="이미 작성된 일기 보기",
                diary_id=existing_event_diary.id,
            )
        )
    elif wants_diary_action:
        actions.append(
            ChatAction(
                type="write_diary",
                label="일기 작성하러 가기",
                diary_date=event_date,
            )
        )
    elif is_diary_lookup(content) and selected_diary:
        actions.append(
            ChatAction(
                type="open_diary",
                label="이 일기 자세히 보기",
                diary_id=selected_diary["diary_id"],
            )
        )
    reply = _normalize_chat_date_format(reply)
    db.add(ChatMessage(
        conversation_id=conversation.id,
        sequence=next_sequence + 1,
        role="assistant",
        content=reply,
    ))
    db.commit()
    return ChatResponse(conversation_id=conversation.id, reply=reply, actions=actions)
