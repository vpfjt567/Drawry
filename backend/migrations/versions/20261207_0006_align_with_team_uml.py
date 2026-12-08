"""팀 최종 UML(최형승)에 맞춰 구조 변경

- themes 테이블 추가 (+ 기본 4종 입력), users/diaries에 theme_id
- users.status 추가
- diaries: visibility를 Boolean으로, theme(문자열) -> theme_id, 그림 컬럼(img_url, image_status, image_error, image_started_at) 추가
- diary_analyses: image_prompt/ai_summaries/ai_review -> analyzed_data(JSONB)로 합침, updated_at 추가
- diary_images, user_settings 삭제 (UML에 없음, 그림은 diaries에서 관리)
- weekly_comics 다시 만들기 (title, summary, img_url, visibility, start_date, end_date)
- weekly_comics_diaries, notifications, chat_logs, chat_messages 추가
- friendships: updated_at 삭제, accepted_at 추가

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-07
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0006"
down_revision: Union[str, None] = "0005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

UUID = postgresql.UUID(as_uuid=True)
STATUS_CHECK = "IN ('pending', 'processing', 'done', 'failed')"

# services/image_theme.py(최형승)의 IMAGE_THEME_PROMPTS와 같은 내용
DEFAULT_THEMES = [
    ("크레파스", "Crayon illustration style with bold waxy strokes, visible grain, and playful hand-drawn color texture."),
    ("수채화", "Watercolor illustration style with translucent washes, soft pigment blooms, and subtle paper texture."),
    ("웹툰", "Korean webtoon illustration style with clean expressive line art, polished cel shading, and vivid but balanced colors."),
    ("색연필", "Colored pencil illustration style with fine directional strokes, layered pencil shading, and a lightly textured paper surface."),
]


def _now(name: str) -> sa.Column:
    return sa.Column(name, sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False)


def _user_fk(name: str = "user_id", ondelete: str = "CASCADE", nullable: bool = False) -> sa.Column:
    return sa.Column(name, UUID, sa.ForeignKey("users.id", ondelete=ondelete), nullable=nullable)


def upgrade() -> None:
    # ---------- themes ----------
    themes = op.create_table(
        "themes",
        sa.Column("id", sa.Integer(), sa.Identity(), primary_key=True),
        sa.Column("img_type", sa.String(length=20), nullable=False, unique=True),
        sa.Column("type_style", sa.Text(), nullable=False),
        sa.Column("font", sa.String(length=50), nullable=True),
    )
    op.bulk_insert(themes, [{"img_type": t, "type_style": s, "font": None} for t, s in DEFAULT_THEMES])

    # ---------- users ----------
    op.add_column("users", sa.Column("theme_id", sa.Integer(), nullable=True))
    op.create_foreign_key("users_theme_id_fkey", "users", "themes", ["theme_id"], ["id"], ondelete="SET NULL")
    op.add_column("users", sa.Column("status", sa.String(length=20), nullable=False, server_default="active"))
    op.create_check_constraint("ck_users_status", "users", "status IN ('active', 'suspended')")

    # ---------- diaries ----------
    # theme(문자열) -> theme_id
    op.add_column("diaries", sa.Column("theme_id", sa.Integer(), nullable=True))
    op.create_foreign_key("diaries_theme_id_fkey", "diaries", "themes", ["theme_id"], ["id"], ondelete="SET NULL")
    op.execute("UPDATE public.diaries d SET theme_id = t.id FROM public.themes t WHERE t.img_type = d.theme")
    op.drop_column("diaries", "theme")
    # visibility: 'private'/'friends' -> Boolean (게시 여부)
    op.add_column("diaries", sa.Column("visibility_new", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.execute("UPDATE public.diaries SET visibility_new = (visibility = 'friends')")
    op.drop_column("diaries", "visibility")
    op.alter_column("diaries", "visibility_new", new_column_name="visibility")
    op.add_column("diaries", sa.Column("img_url", sa.Text(), nullable=True))
    # 0007 removes these worker fields to match the final UML. Keep this
    # historical revision internally valid for fresh database setup.
    op.add_column("diaries", sa.Column("image_status", sa.String(length=12), nullable=False, server_default="pending"))
    op.add_column("diaries", sa.Column("image_error", sa.String(length=40), nullable=True))
    op.add_column("diaries", sa.Column("image_started_at", sa.DateTime(timezone=True), nullable=True))
    op.create_check_constraint("ck_diaries_image_status", "diaries", f"image_status {STATUS_CHECK}")
    op.create_index("ix_diaries_image_status", "diaries", ["image_status", "image_started_at"])

    # ---------- diary_analyses: 세부 필드 -> analyzed_data(JSONB) ----------
    op.add_column("diary_analyses", sa.Column("analyzed_data", postgresql.JSONB(), nullable=False, server_default="{}"))
    op.execute(
        "UPDATE public.diary_analyses SET analyzed_data = jsonb_build_object("
        "'image_prompt', image_prompt, 'ai_summaries', ai_summaries, 'ai_review', ai_review)"
    )
    op.drop_column("diary_analyses", "image_prompt")
    op.drop_column("diary_analyses", "ai_summaries")
    op.drop_column("diary_analyses", "ai_review")
    op.add_column("diary_analyses", _now("updated_at"))

    # ---------- UML에 없는 테이블 삭제 ----------
    op.drop_table("diary_images")
    op.drop_table("user_settings")

    # ---------- weekly_comics: 아직 데이터가 없어 다시 만든다 ----------
    op.drop_table("weekly_comics")
    op.create_table(
        "weekly_comics",
        sa.Column("id", UUID, primary_key=True),
        _user_fk(),
        sa.Column("title", sa.String(length=100), nullable=True),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("img_url", sa.Text(), nullable=True),
        sa.Column("visibility", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        # 0007 removes these worker fields after the final UML alignment.
        sa.Column("status", sa.String(length=12), nullable=False, server_default="pending"),
        sa.Column("error_code", sa.String(length=40), nullable=True),
        _now("created_at"),
        _now("updated_at"),
        sa.UniqueConstraint("user_id", "start_date", name="uq_weekly_comics_user_start"),
        sa.CheckConstraint(f"status {STATUS_CHECK}", name="ck_weekly_comics_status"),
        sa.CheckConstraint("start_date <= end_date", name="ck_weekly_comics_period"),
    )
    op.create_table(
        "weekly_comics_diaries",
        sa.Column("comic_id", UUID, sa.ForeignKey("weekly_comics.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("diary_id", UUID, sa.ForeignKey("diaries.id", ondelete="CASCADE"), primary_key=True),
    )

    # ---------- friendships ----------
    op.drop_column("friendships", "updated_at")
    op.add_column("friendships", sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True))

    # ---------- notifications ----------
    op.create_table(
        "notifications",
        sa.Column("id", UUID, primary_key=True),
        _user_fk(),
        _user_fk("sender_id", ondelete="SET NULL", nullable=True),
        sa.Column("type", sa.String(length=30), nullable=False),
        sa.Column("related_id", UUID, nullable=True),
        sa.Column("is_read", sa.Boolean(), nullable=False, server_default=sa.false()),
        _now("created_at"),
    )
    op.create_index("ix_notifications_user_unread", "notifications", ["user_id", "is_read", "created_at"])

    # ---------- 챗봇 대화 ----------
    op.create_table(
        "chat_logs",
        sa.Column("id", UUID, primary_key=True),
        _user_fk(),
        _now("created_at"),
    )
    op.create_index("ix_chat_logs_user", "chat_logs", ["user_id", "created_at"])
    op.create_table(
        "chat_messages",
        sa.Column("id", UUID, primary_key=True),
        sa.Column("conversation_id", UUID, sa.ForeignKey("chat_logs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("role", sa.String(length=10), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        _now("created_at"),
        sa.CheckConstraint("role IN ('user', 'assistant')", name="ck_chat_messages_role"),
    )
    op.create_index("ix_chat_messages_conversation", "chat_messages", ["conversation_id", "created_at"])

    # 프론트가 공개 키로 직접 접근하지 못하게 RLS만 켜 둔다 (백엔드만 접근)
    for table in ("themes", "weekly_comics", "weekly_comics_diaries", "notifications", "chat_logs", "chat_messages"):
        op.execute(f"ALTER TABLE public.{table} ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    # 구조가 크게 바뀌어 자동으로 되돌리지 않는다. 되돌려야 하면 백엔드 담당과 상의할 것.
    raise NotImplementedError("0006은 자동으로 되돌릴 수 없습니다. 위 주석을 참고하세요.")
