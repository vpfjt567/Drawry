"""users: onboarding_completed 추가, auth.users 외래키(탈퇴 시 연쇄 삭제)

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-07
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0003"
down_revision: Union[str, None] = "0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("onboarding_completed", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    # 혹시 Supabase 계정이 이미 지워진 users 행이 있으면 외래키를 만들 수 없으므로 먼저 정리한다
    op.execute("DELETE FROM public.users u WHERE NOT EXISTS (SELECT 1 FROM auth.users a WHERE a.id = u.id)")
    op.create_foreign_key(
        "fk_users_auth_users",
        "users",
        "users",
        ["id"],
        ["id"],
        referent_schema="auth",
        ondelete="CASCADE",
    )


def downgrade() -> None:
    op.drop_constraint("fk_users_auth_users", "users", type_="foreignkey")
    op.drop_column("users", "onboarding_completed")
