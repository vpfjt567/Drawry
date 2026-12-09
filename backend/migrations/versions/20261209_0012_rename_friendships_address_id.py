"""Rename friendships.addressee_id -> address_id (UML 이름).

공용 DB에는 이 변경이 마이그레이션 파일 없이 이미 적용되어 있었다 (2026-12-09 DB 조회로 확인).
그래서 컬럼이 아직 addressee_id인 DB에서만 바꾸고, 이미 address_id면 아무것도 하지 않는다.
CHECK 제약·uq_friendships_pair·ix_friendships_addressee 인덱스는 컬럼을 따라 자동으로 바뀐다.

Revision ID: 0012
Revises: 0011
Create Date: 2026-12-09
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0012"
down_revision: Union[str, None] = "0011"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (
                SELECT 1 FROM information_schema.columns
                WHERE table_schema = 'public' AND table_name = 'friendships' AND column_name = 'addressee_id'
            ) THEN
                ALTER TABLE public.friendships RENAME COLUMN addressee_id TO address_id;
            END IF;
            IF EXISTS (
                SELECT 1 FROM pg_constraint
                WHERE conname = 'friendships_addressee_id_fkey' AND conrelid = 'public.friendships'::regclass
            ) THEN
                ALTER TABLE public.friendships
                    RENAME CONSTRAINT friendships_addressee_id_fkey TO friendships_address_id_fkey;
            END IF;
        END $$;
        """
    )


def downgrade() -> None:
    op.execute(
        "ALTER TABLE public.friendships "
        "RENAME CONSTRAINT friendships_address_id_fkey TO friendships_addressee_id_fkey"
    )
    op.alter_column("friendships", "address_id", new_column_name="addressee_id")
