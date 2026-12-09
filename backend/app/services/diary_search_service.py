#일기 내용, 날짜, 감정 기반 일기 조회 기능
import uuid

from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.app.services.embedding_service import create_query_embedding

DIARY_SEARCH_LIMIT = 5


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
            WHERE d.user_id = :user_id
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
