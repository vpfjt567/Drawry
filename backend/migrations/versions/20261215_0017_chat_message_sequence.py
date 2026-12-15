"""Add a stable order to messages inside each chat conversation.

Revision ID: 0017
Revises: 0016
Create Date: 2026-12-15
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0017"
down_revision: Union[str, None] = "0016"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("chat_messages", sa.Column("sequence", sa.Integer(), nullable=True))
    op.execute(sa.text("""
        WITH ordered_messages AS (
            SELECT
                message_id,
                ROW_NUMBER() OVER (
                    PARTITION BY conversation_id
                    ORDER BY created_at ASC,
                        CASE WHEN role = 'user' THEN 0 ELSE 1 END ASC,
                        message_id ASC
                ) AS message_sequence
            FROM chat_messages
        )
        UPDATE chat_messages AS message
        SET sequence = ordered_messages.message_sequence
        FROM ordered_messages
        WHERE message.message_id = ordered_messages.message_id
    """))
    op.alter_column("chat_messages", "sequence", nullable=False)
    op.create_unique_constraint(
        "uq_chat_messages_conversation_sequence",
        "chat_messages",
        ["conversation_id", "sequence"],
    )


def downgrade() -> None:
    op.drop_constraint("uq_chat_messages_conversation_sequence", "chat_messages", type_="unique")
    op.drop_column("chat_messages", "sequence")
