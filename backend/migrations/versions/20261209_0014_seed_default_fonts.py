"""fonts: 가입 설정 화면의 기본 글씨체 4종 입력.

이미 같은 이름(font_name)이 있으면 건너뛴다 (다시 실행해도 안전).
font_family는 CSS font-family 값으로, 프론트가 같은 이름으로 글꼴을 불러와야 한다.

Revision ID: 0014
Revises: 0013
Create Date: 2026-12-09
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0014"
down_revision: Union[str, None] = "0013"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# (화면 이름, CSS font-family) - 화면 순서대로
DEFAULT_FONTS = [
    ("고운바탕", "Gowun Batang"),
    ("프리텐다드", "Pretendard"),
    ("나눔펜", "Nanum Pen Script"),
    ("고운돋움", "Gowun Dodum"),
]


def upgrade() -> None:
    stmt = sa.text(
        "INSERT INTO public.fonts (font_name, font_family) VALUES (:name, :family) "
        "ON CONFLICT (font_name) DO NOTHING"
    )
    for name, family in DEFAULT_FONTS:
        op.get_bind().execute(stmt, {"name": name, "family": family})


def downgrade() -> None:
    op.get_bind().execute(
        sa.text("DELETE FROM public.fonts WHERE font_name = ANY(:names)"),
        {"names": [name for name, _ in DEFAULT_FONTS]},
    )
