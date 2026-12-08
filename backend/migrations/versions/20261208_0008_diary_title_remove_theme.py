"""Add diary title and remove diary theme reference.

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-08
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0008"
down_revision: Union[str, None] = "0007"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_constraint("diaries_theme_id_fkey", "diaries", type_="foreignkey")
    op.drop_column("diaries", "theme_id")
    op.add_column("diaries", sa.Column("title", sa.String(), nullable=True))


def downgrade() -> None:
    op.drop_column("diaries", "title")
    op.add_column("diaries", sa.Column("theme_id", sa.Integer(), nullable=True))
    op.create_foreign_key(
        "diaries_theme_id_fkey",
        "diaries",
        "themes",
        ["theme_id"],
        ["theme_id"],
        ondelete="SET NULL",
    )
