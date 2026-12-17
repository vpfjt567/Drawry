#일기 내용, 날짜, 감정 기반 일기 조회 기능
import uuid

from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.app.services.embedding_service import create_query_embedding

DIARY_SEARCH_LIMIT = 5
EMOTION_TERMS = {
    "슬픔": ("슬픔", "슬프", "슬펐", "슬픈", "우울", "서운", "비참", "외로"),
    "기쁨": ("기쁨", "기쁘", "기뻤", "기쁜", "행복", "즐겁", "신남", "설렘", "뿌듯"),
    "분노": ("분노", "화남", "화가", "짜증", "분개"),
    "불안": ("불안", "걱정", "초조", "긴장", "두려", "무서"),
    "피로함": ("피로", "피곤", "지침", "지쳤", "지친", "녹초", "무기력"),
    "평온": ("평온", "편안", "차분", "안정", "잔잔"),
    "놀람": ("놀람", "놀라", "당황", "충격"),
}
STRONGEST_WORDS = ("가장", "제일", "최고", "가장 크게", "최고로", "제일 크게")
EMOTION_LOOKBACK_WORDS = ("언제", "날", "날짜", "기억", "일기", "썼", "있었")
DIARY_LOOKUP_WORDS = (
    "일기", "기록", "언제", "그날", "그때", "지난", "저번", "전에",
    "기억", "뭐 했", "무슨 일", "찾아", "검색", "감정",
)


def is_diary_lookup(query: str) -> bool:
    return detect_emotion_search(query) is not None or any(
        word in query for word in DIARY_LOOKUP_WORDS
    )


def detect_emotion_search(query: str) -> tuple[str, bool] | None:
    """Return (canonical emotion, strongest-only) for explicit diary lookups."""
    if not any(word in query for word in EMOTION_LOOKBACK_WORDS):
        return None
    for emotion, terms in EMOTION_TERMS.items():
        if any(term in query for term in terms):
            strongest = any(word in query for word in STRONGEST_WORDS)
            return emotion, strongest
    return None


def search_diaries_by_emotion(
    db: Session,
    user_id: uuid.UUID,
    emotion: str,
    strongest_only: bool = False,
) -> list[dict]:
    terms = EMOTION_TERMS[emotion]
    pattern_conditions = " OR ".join(
        f"lower(a.emotion) LIKE :term_{index}" for index in range(len(terms))
    )
    strongest_clause = "AND a.emotion_rate = max_rate.max_rate" if strongest_only else ""
    max_rate_join = (
        "JOIN (SELECT MAX(a2.emotion_rate) AS max_rate "
        "FROM public.diaries_ai_analysis AS a2 "
        "JOIN public.diaries AS d2 ON d2.diary_id = a2.diary_id "
        f"WHERE d2.user_id = :user_id AND d2.status = 'completed' AND ({' OR '.join(f'lower(a2.emotion) LIKE :term_{i}' for i in range(len(terms)))})"
        ") AS max_rate ON TRUE"
        if strongest_only else ""
    )
    rows = db.execute(
        text(
            f"""
            SELECT d.diary_id, d.date AS diary_date, d.title,
                   a.emotion, a.emotion_rate, a.keywords,
                   a.analyzed_data ->> 'ai_summaries' AS ai_summaries,
                   a.analyzed_data ->> 'ai_review' AS ai_review
            FROM public.diaries AS d
            JOIN public.diaries_ai_analysis AS a ON a.diary_id = d.diary_id
            {max_rate_join}
            WHERE d.user_id = :user_id AND d.status = 'completed' AND ({pattern_conditions})
            {strongest_clause}
            ORDER BY d.date DESC
            """
        ),
        {
            "user_id": user_id,
            **{f"term_{index}": f"%{term.lower()}%" for index, term in enumerate(terms)},
        },
    ).mappings()
    return [dict(row) for row in rows]


def search_diaries(
    db: Session,
    user_id: uuid.UUID,
    query: str,
) -> list[dict]:
    query_vector = create_query_embedding(query)
    rows = db.execute(
        text(
            """
            SELECT
                d.diary_id,
                d.date AS diary_date,
                d.title,
                a.emotion,
                a.emotion_rate,
                a.keywords,
                a.analyzed_data ->> 'ai_summaries' AS ai_summaries,
                a.analyzed_data ->> 'ai_review' AS ai_review,
                de.embedding OPERATOR(extensions.<=>)
                    CAST(:query_vector AS extensions.vector(1536)) AS distance
            FROM public.diary_embedding AS de
            JOIN public.diaries AS d
                ON d.diary_id = de.diary_id
            LEFT JOIN public.diaries_ai_analysis AS a
                ON a.diary_id = d.diary_id
            WHERE d.user_id = :user_id AND d.status = 'completed'
            ORDER BY distance ASC
            LIMIT :limit
            """
        ),
        {
            "query_vector": query_vector,
            "user_id": user_id,
            "limit": DIARY_SEARCH_LIMIT,
        },
    ).mappings()
    return [dict(row) for row in rows]
