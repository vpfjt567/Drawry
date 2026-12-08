"""Separate fonts from image themes.

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-08
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0009"
down_revision: Union[str, None] = "0008"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "fonts",
        sa.Column("font_id", sa.Integer(), sa.Identity(), primary_key=True),
        sa.Column("font_name", sa.String(length=50), nullable=False, unique=True),
        sa.Column("font_family", sa.String(length=100), nullable=False),
    )

    # Preserve any existing font options and user selections before removing
    # the old themes.font column.
    op.execute(
        "INSERT INTO public.fonts (font_name, font_family) "
        "SELECT DISTINCT btrim(font), btrim(font) FROM public.themes "
        "WHERE font IS NOT NULL AND btrim(font) <> ''"
    )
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
        "SELECT u.id, f.font_id FROM public.users AS u "
        "JOIN public.themes AS t ON t.theme_id = u.theme_id "
        "JOIN public.fonts AS f ON f.font_family = btrim(t.font) "
        "WHERE t.font IS NOT NULL"
    )
    op.drop_column("themes", "font")
    op.execute("ALTER TABLE public.fonts ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE public.user_font_preferences ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    # A user can now select a font independently of the image theme, so a
    # single themes.font value cannot represent the new data without loss.
    raise NotImplementedError("0009 cannot be downgraded without losing independent font selections.")
