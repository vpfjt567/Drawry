"""더 이상 사용하지 않는 이미지 생성 횟수 테이블 삭제.

Revision ID: 0021
Revises: 0020
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0021"
down_revision: Union[str, None] = "0020"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_table("image_generation_usage", schema="public")


def downgrade() -> None:
    # 테이블 구조만 복원한다. 삭제된 사용량 데이터는 복구되지 않는다.
    op.create_table(
        "image_generation_usage",
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("usage_date", sa.Date(), nullable=False),
        sa.Column("count", sa.Integer(), nullable=False, server_default="0"),
        sa.ForeignKeyConstraint(["user_id"], ["public.users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id", "usage_date"),
        schema="public",
    )
    op.execute("ALTER TABLE public.image_generation_usage ENABLE ROW LEVEL SECURITY")
