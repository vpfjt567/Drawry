"""users: 드루어리 닉네임(site_name), 출생연도(birth_year), 성별(gender) 추가 (2026-12-09 회의).

- site_name: 가입 화면에서 직접 정하는 닉네임. 한글 완성형 2~10자, 중복 불가. 정하기 전에는 NULL
- birth_year / gender: 마이페이지에서만 보여 준다. gender는 male / female
- 기존 사용자는 세 값이 모두 NULL → 프론트가 가입 설정 화면으로 보내 입력받는다

Revision ID: 0013
Revises: 0012
Create Date: 2026-12-09
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0013"
down_revision: Union[str, None] = "0012"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("users", sa.Column("site_name", sa.String(length=10), nullable=True))
    op.add_column("users", sa.Column("birth_year", sa.SmallInteger(), nullable=True))
    op.add_column("users", sa.Column("gender", sa.String(length=6), nullable=True))

    op.create_unique_constraint("uq_users_site_name", "users", ["site_name"])
    op.create_check_constraint("ck_users_site_name", "users", "site_name ~ '^[가-힣]{2,10}$'")
    op.create_check_constraint("ck_users_birth_year", "users", "birth_year BETWEEN 1900 AND 2100")
    op.create_check_constraint("ck_users_gender", "users", "gender IN ('male', 'female')")

    # 닉네임을 정하지 않았으면 가입 설정을 다시 하도록 (기존 사용자 포함)
    op.execute("UPDATE public.users SET onboarding_completed = false WHERE site_name IS NULL")


def downgrade() -> None:
    op.drop_constraint("ck_users_gender", "users", type_="check")
    op.drop_constraint("ck_users_birth_year", "users", type_="check")
    op.drop_constraint("ck_users_site_name", "users", type_="check")
    op.drop_constraint("uq_users_site_name", "users", type_="unique")
    op.drop_column("users", "gender")
    op.drop_column("users", "birth_year")
    op.drop_column("users", "site_name")
