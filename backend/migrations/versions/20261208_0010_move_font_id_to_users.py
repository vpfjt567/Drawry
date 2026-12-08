"""Move each user's font choice onto users.font_id.

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-08
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0010"
down_revision: Union[str, None] = "0009"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("users", sa.Column("font_id", sa.Integer(), nullable=True))
    op.execute(
        "UPDATE public.users AS u SET font_id = p.font_id "
        "FROM public.user_font_preferences AS p WHERE p.user_id = u.id"
    )
    op.create_foreign_key(
        "users_font_id_fkey",
        "users",
        "fonts",
        ["font_id"],
        ["font_id"],
        ondelete="SET NULL",
    )
    op.drop_table("user_font_preferences")


def downgrade() -> None:
    op.create_table(
        "user_font_preferences",
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "font_id",
            sa.Integer(),
            sa.ForeignKey("fonts.font_id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.execute(
        "INSERT INTO public.user_font_preferences (user_id, font_id) "
        "SELECT id, font_id FROM public.users WHERE font_id IS NOT NULL"
    )
    op.execute("ALTER TABLE public.user_font_preferences ENABLE ROW LEVEL SECURITY")
    op.drop_constraint("users_font_id_fkey", "users", type_="foreignkey")
    op.drop_column("users", "font_id")
