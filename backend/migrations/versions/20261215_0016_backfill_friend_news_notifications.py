"""Backfill existing public friend activity into notifications.

Revision ID: 0016
Revises: 0015
Create Date: 2026-12-15
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0016"
down_revision: Union[str, None] = "0015"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Keep the current feed's latest 20 public diary items per recipient.
    op.execute(sa.text("""
        WITH ranked AS (
            SELECT
                gen_random_uuid() AS notification_id,
                CASE WHEN f.request_id = d.user_id THEN f.address_id ELSE f.request_id END AS recipient_id,
                d.user_id AS sender_id,
                d.diary_id AS related_id,
                d.created_at,
                ROW_NUMBER() OVER (
                    PARTITION BY CASE WHEN f.request_id = d.user_id THEN f.address_id ELSE f.request_id END
                    ORDER BY d.created_at DESC, d.diary_id
                ) AS position
            FROM diaries AS d
            JOIN friendships AS f
              ON f.status = 'accepted'
             AND (f.request_id = d.user_id OR f.address_id = d.user_id)
            WHERE d.visibility IS TRUE
              AND d.status = 'completed'
        )
        INSERT INTO notifications (notification_id, user_id, sender_id, type, related_id, is_read, created_at)
        SELECT r.notification_id, r.recipient_id, r.sender_id, 'diary', r.related_id, FALSE, r.created_at
        FROM ranked AS r
        WHERE r.position <= 20
          AND NOT EXISTS (
              SELECT 1 FROM notifications AS n
              WHERE n.user_id = r.recipient_id AND n.type = 'diary' AND n.related_id = r.related_id
          )
    """))

    # Seed each recipient with each friend's latest public weekly comic.
    op.execute(sa.text("""
        WITH ranked AS (
            SELECT
                gen_random_uuid() AS notification_id,
                CASE WHEN f.request_id = c.user_id THEN f.address_id ELSE f.request_id END AS recipient_id,
                c.user_id AS sender_id,
                c.comic_id AS related_id,
                now() AS created_at,
                ROW_NUMBER() OVER (
                    PARTITION BY CASE WHEN f.request_id = c.user_id THEN f.address_id ELSE f.request_id END, c.user_id
                    ORDER BY c.start_date DESC, c.comic_id
                ) AS position
            FROM weekly_comics AS c
            JOIN friendships AS f
              ON f.status = 'accepted'
             AND (f.request_id = c.user_id OR f.address_id = c.user_id)
            WHERE c.visibility IS TRUE
        )
        INSERT INTO notifications (notification_id, user_id, sender_id, type, related_id, is_read, created_at)
        SELECT r.notification_id, r.recipient_id, r.sender_id, 'weekly_comic', r.related_id, FALSE, r.created_at
        FROM ranked AS r
        WHERE r.position = 1
          AND NOT EXISTS (
              SELECT 1 FROM notifications AS n
              WHERE n.user_id = r.recipient_id AND n.type = 'weekly_comic' AND n.related_id = r.related_id
          )
    """))


def downgrade() -> None:
    # These are ordinary unread notifications after migration and may have been read.
    # Keep user state intact on downgrade.
    pass
