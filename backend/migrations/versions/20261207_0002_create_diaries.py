"""diaries 테이블 생성 (하루 1개 제약)

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-07
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0002"
down_revision: Union[str, None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "diaries",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("diary_date", sa.Date(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("theme", sa.String(length=10), nullable=True),
        sa.Column("visibility", sa.String(length=10), nullable=False, server_default="private"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("user_id", "diary_date", name="uq_diaries_user_date"),
    )
    op.create_index("ix_diaries_user_date", "diaries", ["user_id", "diary_date"])
    # 프론트가 공개 키로 직접 접근하지 못하게 RLS만 켜 둔다 (백엔드만 접근)
    op.execute("ALTER TABLE public.diaries ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    op.drop_index("ix_diaries_user_date", table_name="diaries")
    op.drop_table("diaries")
