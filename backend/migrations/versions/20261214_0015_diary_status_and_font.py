"""Add diary save status and per-diary font preference.

Revision ID: 0015
Revises: 0014
Create Date: 2026-12-14
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0015"
down_revision: Union[str, None] = "0014"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Existing rows represent diaries that were already fully saved.
    op.add_column(
        "diaries",
        sa.Column("status", sa.String(length=20), nullable=False, server_default="completed"),
    )
    op.create_check_constraint(
        "ck_diaries_status",
        "diaries",
        "status IN ('draft', 'completed')",
    )
    op.add_column("diaries", sa.Column("font_id", sa.Integer(), nullable=True))
    op.create_foreign_key(
        "diaries_font_id_fkey",
        "diaries",
        "fonts",
        ["font_id"],
        ["font_id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint("diaries_font_id_fkey", "diaries", type_="foreignkey")
    op.drop_column("diaries", "font_id")
    op.drop_constraint("ck_diaries_status", "diaries", type_="check")
    op.drop_column("diaries", "status")
