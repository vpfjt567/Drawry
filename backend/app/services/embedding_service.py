#일기 요약 및 공감 조언 글 임베딩 기능
from uuid import UUID
from sqlalchemy import text
from sqlalchemy.orm import Session
from backend.app.core.common import client

EMBEDDING_MODEL = "text-embedding-3-small"
EMBEDDING_DIMENSIONS=1536

#일기 조회를 한 쿼리를 pgvector로 변환
def create_query_embedding(query: str) -> str:
    query = query.strip()
    if not query:
        raise ValueError("검색 문장이 비어 있습니다.")

    result = client.embeddings.create(
        model=EMBEDDING_MODEL,
        input=query,
    )
    embedding = result.data[0].embedding
    if len(embedding) != EMBEDDING_DIMENSIONS:
        raise ValueError(f"임베딩 차원: {len(embedding)}")
    return "[" + ",".join(str(value) for value in embedding) + "]"


#임베딩 저장
def save_diary_embedding(
        db: Session,
        diary_id: UUID,
        ai_summaries: str,
        ai_review: str,
) -> None:
    #ai_summaries + ai_review -> 하나로 임베딩
    content = f'일기 요약: {ai_summaries} \n 코멘트: {ai_review}'

    result = client.embeddings.create(
        model=EMBEDDING_MODEL,
        input=content,
    )
    embedding = result.data[0].embedding

    if len(embedding) != EMBEDDING_DIMENSIONS:
        raise ValueError(f"임베딩 차원: {len(embedding)}")

    #pgvector용 문자열 변환
    vector_value = "[" + ",".join(str(value) for value in embedding) +"]"

    db.execute(
        text("""
            INSERT INTO public.diary_embedding
                (diary_id, embedding, model_name)
            VALUES
                (:diary_id, CAST(:embedding AS extensions.vector(1536)), :model_name)
            ON CONFLICT (diary_id) DO UPDATE SET
                embedding = EXCLUDED.embedding,
                model_name = EXCLUDED.model_name,
                updated_at = now()
        """),
        {
            "diary_id": diary_id,
            "embedding": vector_value,
            "model_name": EMBEDDING_MODEL,
        },
    )
