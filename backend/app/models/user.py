"""users 테이블: 서비스 사용자 프로필. id는 Supabase auth.users.id와 같은 값(UUID)."""
import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean, CheckConstraint, DateTime, ForeignKey, Integer, SmallInteger, String, Text, UniqueConstraint, func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base

USER_STATUSES = ("active", "suspended")
GENDERS = ("male", "female")
# 드루어리 닉네임: 한글 완성형 2~10자 (자음·모음만, 영문, 숫자, 공백 불가)
SITE_NAME_PATTERN = r"^[가-힣]{2,10}$"


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("status IN ('active', 'suspended')", name="ck_users_status"),
        UniqueConstraint("site_name", name="uq_users_site_name"),
        CheckConstraint(f"site_name ~ '{SITE_NAME_PATTERN}'", name="ck_users_site_name"),
        CheckConstraint("birth_year BETWEEN 1900 AND 2100", name="ck_users_birth_year"),
        CheckConstraint("gender IN ('male', 'female')", name="ck_users_gender"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)  # 카카오는 없을 수 있음
    nickname: Mapped[str] = mapped_column(String(30), nullable=False)  # 소셜 로그인에서 받은 이름 (화면에는 안 씀)
    # 드루어리 닉네임 (가입 화면에서 직접 정함, 중복 불가). 화면 표시·친구 검색에 쓴다. 정하기 전에는 NULL
    site_name: Mapped[str | None] = mapped_column(String(10), nullable=True)
    # 마이페이지에서만 보여 주는 정보. 가입 화면에서 입력하기 전에는 NULL
    birth_year: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)  # 출생연도 (나이는 계산해서 쓴다)
    gender: Mapped[str | None] = mapped_column(String(6), nullable=True)  # male / female
    # 예전 친구 검색용 코드 (영문 대문자+숫자 6자리). 2026-12-09 회의로 친구 검색은 site_name으로 바뀜
    user_code: Mapped[str] = mapped_column(String(6), nullable=False, unique=True)
    profile_image_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    # 기본으로 쓸 그림 테마. 테마가 지워지면 NULL
    theme_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("themes.theme_id", ondelete="SET NULL"), nullable=True
    )
    font_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("fonts.font_id", ondelete="SET NULL"), nullable=True
    )
    # active: 정상 / suspended: 이용 정지 (탈퇴는 행 자체를 삭제)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active", server_default="active")
    # 첫 로그인 후 처음 설정을 마쳤는지. false면 프론트가 첫 설정 화면으로 보낸다
    onboarding_completed: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    # 참고: users.id -> auth.users.id 외래키(ON DELETE CASCADE)는 마이그레이션 0003에서만 만든다.
    # (auth 스키마는 Supabase가 관리하므로 모델에는 선언하지 않는다)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
