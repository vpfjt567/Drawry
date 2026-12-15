"""diaries_ai_analysis: 감정 강도(emotion_rate) 범위를 1~5에서 1~10으로 확장.

LLM 분석 프롬프트가 1~10 정수를 내도록 바뀌었다 (형승, 34d47c3).
기존 제약 이름이 환경마다 다를 수 있어 (0004의 ck_diary_analyses_emotion_rate 등)
emotion_rate를 검사하는 CHECK 제약을 모두 지우고 새로 만든다. 다시 실행해도 안전하다.

기존 일기 값(1~5 기준)은 바꾸지 않는다.

Revision ID: 0019
Revises: 0018
Create Date: 2026-12-15
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0019"
down_revision: Union[str, None] = "0018"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

CONSTRAINT_NAME = "ck_diaries_ai_analysis_emotion_rate"

_DROP_EMOTION_RATE_CHECKS = """
DO $$
DECLARE c record;
BEGIN
    FOR c IN
        SELECT con.conname
        FROM pg_constraint con
        JOIN pg_class rel ON rel.oid = con.conrelid
        JOIN pg_namespace nsp ON nsp.oid = rel.relnamespace
        WHERE nsp.nspname = 'public'
          AND rel.relname = 'diaries_ai_analysis'
          AND con.contype = 'c'
          AND pg_get_constraintdef(con.oid) ILIKE '%emotion_rate%'
    LOOP
        EXECUTE format('ALTER TABLE public.diaries_ai_analysis DROP CONSTRAINT %I', c.conname);
    END LOOP;
END $$;
"""


def upgrade() -> None:
    op.execute(_DROP_EMOTION_RATE_CHECKS)
    op.execute(
        f"ALTER TABLE public.diaries_ai_analysis ADD CONSTRAINT {CONSTRAINT_NAME} "
        "CHECK (emotion_rate BETWEEN 1 AND 10)"
    )


def downgrade() -> None:
    # 되돌릴 때는 6 이상 값을 5로 낮춰야 제약을 다시 걸 수 있다
    op.execute(_DROP_EMOTION_RATE_CHECKS)
    op.execute("UPDATE public.diaries_ai_analysis SET emotion_rate = 5 WHERE emotion_rate > 5")
    op.execute(
        f"ALTER TABLE public.diaries_ai_analysis ADD CONSTRAINT {CONSTRAINT_NAME} "
        "CHECK (emotion_rate BETWEEN 1 AND 5)"
    )
