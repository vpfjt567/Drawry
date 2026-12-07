"""나머지 기능 테이블 생성 + users.user_code

diary_analyses, diary_images, image_generation_usage, character_settings,
user_settings, weekly_comics, friendships

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-07
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0004"
down_revision: Union[str, None] = "0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

UUID = postgresql.UUID(as_uuid=True)
STATUS_CHECK = "status IN ('pending', 'processing', 'done', 'failed')"
NEW_TABLES = [
    "diary_analyses", "diary_images", "image_generation_usage", "character_settings",
    "user_settings", "weekly_comics", "friendships",
]


def _timestamps(updated: bool = True) -> list[sa.Column]:
    cols = [sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False)]
    if updated:
        cols.append(sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False))
    return cols


def _user_fk(name: str = "user_id", **kw) -> sa.Column:
    return sa.Column(name, UUID, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, **kw)


def upgrade() -> None:
    # --- users.user_code: 기존 사용자에게도 코드를 채운 뒤 NOT NULL + UNIQUE ---
    op.add_column("users", sa.Column("user_code", sa.String(length=6), nullable=True))
    op.execute("UPDATE public.users SET user_code = upper(substr(md5(random()::text || id::text), 1, 6))")
    op.alter_column("users", "user_code", nullable=False)
    op.create_unique_constraint("users_user_code_key", "users", ["user_code"])

    # --- 일기 분석 결과 (일기당 1개) ---
    op.create_table(
        "diary_analyses",
        sa.Column("id", UUID, primary_key=True),
        sa.Column("diary_id", UUID, sa.ForeignKey("diaries.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("emotion", sa.String(length=20), nullable=False),
        sa.Column("emotion_rate", sa.SmallInteger(), nullable=False),
        sa.Column("keywords", postgresql.ARRAY(sa.Text()), nullable=False, server_default="{}"),
        sa.Column("image_prompt", sa.Text(), nullable=False),
        sa.Column("ai_summaries", sa.Text(), nullable=False),
        sa.Column("ai_review", sa.Text(), nullable=False),
        sa.Column("safety_flag", sa.Boolean(), nullable=True),
        *_timestamps(updated=False),
        sa.CheckConstraint("emotion_rate BETWEEN 1 AND 5", name="ck_diary_analyses_emotion_rate"),
    )
    # 키워드 검색(챗봇)용 GIN 인덱스
    op.create_index("ix_diary_analyses_keywords", "diary_analyses", ["keywords"], postgresql_using="gin")

    # --- 그림 생성 작업 (일기당 1개) ---
    op.create_table(
        "diary_images",
        sa.Column("id", UUID, primary_key=True),
        sa.Column("diary_id", UUID, sa.ForeignKey("diaries.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("status", sa.String(length=12), nullable=False, server_default="pending"),
        sa.Column("image_path", sa.Text(), nullable=True),
        sa.Column("error_code", sa.String(length=40), nullable=True),
        sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        *_timestamps(),
        sa.CheckConstraint(STATUS_CHECK, name="ck_diary_images_status"),
    )
    op.create_index("ix_diary_images_status_started", "diary_images", ["status", "started_at"])

    # --- 하루 생성 횟수 ---
    op.create_table(
        "image_generation_usage",
        _user_fk(primary_key=True),
        sa.Column("usage_date", sa.Date(), primary_key=True),
        sa.Column("count", sa.Integer(), nullable=False, server_default="0"),
    )

    # --- 캐릭터 설정 / 화면 설정 (users와 1:1) ---
    op.create_table(
        "character_settings",
        _user_fk(primary_key=True),
        sa.Column("base_settings", postgresql.JSONB(), nullable=False, server_default="{}"),
        sa.Column("extra_settings", postgresql.JSONB(), nullable=False, server_default="{}"),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_table(
        "user_settings",
        _user_fk(primary_key=True),
        sa.Column("ui_theme", sa.String(length=20), nullable=False, server_default="default"),
        sa.Column("default_image_theme", sa.String(length=10), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    # --- 주간 만화 (사용자당 주 1개) ---
    op.create_table(
        "weekly_comics",
        sa.Column("id", UUID, primary_key=True),
        _user_fk(),
        sa.Column("week_start", sa.Date(), nullable=False),
        sa.Column("status", sa.String(length=12), nullable=False, server_default="pending"),
        sa.Column("image_path", sa.Text(), nullable=True),
        sa.Column("error_code", sa.String(length=40), nullable=True),
        *_timestamps(),
        sa.UniqueConstraint("user_id", "week_start", name="uq_weekly_comics_user_week"),
        sa.CheckConstraint(STATUS_CHECK, name="ck_weekly_comics_status"),
    )

    # --- 친구 ---
    op.create_table(
        "friendships",
        sa.Column("id", UUID, primary_key=True),
        _user_fk("requester_id"),
        _user_fk("addressee_id"),
        sa.Column("status", sa.String(length=10), nullable=False, server_default="pending"),
        *_timestamps(),
        sa.CheckConstraint("requester_id <> addressee_id", name="ck_friendships_not_self"),
        sa.CheckConstraint("status IN ('pending', 'accepted')", name="ck_friendships_status"),
    )
    op.create_index("ix_friendships_addressee", "friendships", ["addressee_id", "status"])
    # A->B 와 B->A 요청이 동시에 존재하지 않도록, 두 id의 순서를 무시한 유니크 인덱스
    op.execute(
        "CREATE UNIQUE INDEX uq_friendships_pair ON public.friendships "
        "(LEAST(requester_id, addressee_id), GREATEST(requester_id, addressee_id))"
    )

    # 프론트가 공개 키로 직접 접근하지 못하게 RLS만 켜 둔다 (백엔드만 접근)
    for table in NEW_TABLES:
        op.execute(f"ALTER TABLE public.{table} ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    for table in reversed(NEW_TABLES):
        op.drop_table(table)
    op.drop_constraint("users_user_code_key", "users", type_="unique")
    op.drop_column("users", "user_code")
