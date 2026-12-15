"""fonts: 고운돋움을 싱글데이(Single Day)로 교체.

줄을 지우지 않고 값만 바꾼다. 이미 고운돋움으로 쓴 일기(diaries.font_id)와
사용자 설정(users.font_id)이 같은 id를 가리키므로, 그대로 싱글데이로 보이게 된다.
다시 실행해도 안전하다 (싱글데이가 이미 있으면 바꾸지 않고, 없으면 새로 넣는다).

프론트는 font_family 값과 같은 이름("Single Day")으로 웹 글꼴을 불러와야 한다.

Revision ID: 0018
Revises: 0017
Create Date: 2026-12-15
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0018"
down_revision: Union[str, None] = "0017"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

OLD_NAME, OLD_FAMILY = "고운돋움", "Gowun Dodum"
NEW_NAME, NEW_FAMILY = "싱글데이", "Single Day"


def _replace(from_name: str, to_name: str, to_family: str) -> None:
    bind = op.get_bind()
    # 1) 기존 줄의 이름·글꼴만 바꾼다 (id 유지)
    bind.execute(
        sa.text(
            "UPDATE public.fonts SET font_name = :to_name, font_family = :to_family "
            "WHERE font_name = :from_name "
            "AND NOT EXISTS (SELECT 1 FROM public.fonts WHERE font_name = :to_name)"
        ),
        {"from_name": from_name, "to_name": to_name, "to_family": to_family},
    )
    # 2) 바꿀 줄이 없었다면 새로 넣는다
    bind.execute(
        sa.text(
            "INSERT INTO public.fonts (font_name, font_family) VALUES (:to_name, :to_family) "
            "ON CONFLICT (font_name) DO NOTHING"
        ),
        {"to_name": to_name, "to_family": to_family},
    )


def upgrade() -> None:
    _replace(OLD_NAME, NEW_NAME, NEW_FAMILY)


def downgrade() -> None:
    _replace(NEW_NAME, OLD_NAME, OLD_FAMILY)
