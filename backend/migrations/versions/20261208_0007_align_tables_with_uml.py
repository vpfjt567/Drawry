"""Align non-users tables with the latest UML.

The users table is intentionally not altered by this migration.

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-08
"""
from typing import Sequence, Union

from alembic import op

revision: str = "0007"
down_revision: Union[str, None] = "0006"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # themes: id -> theme_id
    op.alter_column("themes", "id", new_column_name="theme_id")

    # diaries: rename UML columns; remove image worker fields omitted from UML.
    op.drop_index("ix_diaries_image_status", table_name="diaries")
    op.drop_constraint("ck_diaries_image_status", "diaries", type_="check")
    op.alter_column("diaries", "id", new_column_name="diary_id")
    op.alter_column("diaries", "diary_date", new_column_name="date")
    op.drop_column("diaries", "image_status")
    op.drop_column("diaries", "image_error")
    op.drop_column("diaries", "image_started_at")
    
    # Keep emotion, emotion_rate, keywords and analyzed_data; they already
    # match the diagram. Rename the table and its primary key.
    op.rename_table("diary_analyses", "diaries_ai_analysis")
    op.alter_column("diaries_ai_analysis", "id", new_column_name="analysis_id")
    op.execute("ALTER TABLE public.diaries_ai_analysis DROP COLUMN IF EXISTS safety_flag")

    # weekly_comics: remove generation/status and timestamp columns omitted from UML.
    op.drop_constraint("ck_weekly_comics_status", "weekly_comics", type_="check")
    op.alter_column("weekly_comics", "id", new_column_name="comic_id")
    op.drop_column("weekly_comics", "status")
    op.drop_column("weekly_comics", "error_code")
    op.drop_column("weekly_comics", "created_at")
    op.drop_column("weekly_comics", "updated_at")

    # friendships: id -> friendship_id, requester_id -> request_id.
    op.alter_column("friendships", "id", new_column_name="friendship_id")
    op.alter_column("friendships", "requester_id", new_column_name="request_id")

    # notifications: id -> notification_id.
    op.alter_column("notifications", "id", new_column_name="notification_id")

    # chat_logs.id is the UML conversation_id; message id -> message_id.
    op.alter_column("chat_logs", "id", new_column_name="conversation_id")
    op.alter_column("chat_messages", "id", new_column_name="message_id")


def downgrade() -> None:
    # Removed values cannot be reconstructed, so downgrade is intentionally
    # unsupported. Restore from a backup if rollback is required.
    raise NotImplementedError("0007 drops UML-excluded columns and cannot be downgraded safely.")
