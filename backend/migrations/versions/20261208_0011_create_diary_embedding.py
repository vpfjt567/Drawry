"""Create one vector embedding per diary.

Uses OpenAI text-embedding-3-small by default (1536 dimensions).

Revision ID: 0011
Revises: 0010
Create Date: 2026-12-08
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0011"
down_revision: Union[str, None] = "0010"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA extensions")
    op.execute(
        """
        CREATE TABLE public.diary_embedding (
            diary_id uuid PRIMARY KEY
                REFERENCES public.diaries(diary_id) ON DELETE CASCADE,
            embedding extensions.vector(1536) NOT NULL,
            model_name varchar(100) NOT NULL DEFAULT 'text-embedding-3-small',
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    op.execute(
        "CREATE INDEX ix_diary_embedding_embedding_hnsw "
        "ON public.diary_embedding USING hnsw (embedding vector_cosine_ops)"
    )
    op.execute("ALTER TABLE public.diary_embedding ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    op.execute("DROP TABLE public.diary_embedding")
