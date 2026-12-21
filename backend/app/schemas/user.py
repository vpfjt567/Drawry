"""/users/me 요청·응답 형식."""
import re
import uuid
from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from backend.app.models.user import SITE_NAME_PATTERN

SITE_NAME_RE = re.compile(SITE_NAME_PATTERN)
SITE_NAME_RULE = "닉네임은 한글 2~10자로 입력해 주세요. (공백·영문·숫자·자음/모음만은 사용할 수 없어요)"


def normalize_site_name(value: str) -> str:
    return value.strip()


def is_valid_site_name(value: str) -> bool:
    return bool(SITE_NAME_RE.fullmatch(value))


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    nickname: str  # 소셜 로그인 이름 (화면에는 site_name을 쓴다)
    site_name: str | None  # 드루어리 닉네임. null이면 아직 가입 설정 전
    user_code: str  # 예전 친구 코드 (현재 미사용)
    email: str | None
    birth_year: int | None  # 출생연도 (마이페이지 전용)
    gender: Literal["male", "female"] | None  # 마이페이지 전용
    profile_image_url: str | None
    theme_id: int | None  # 기본 그림 테마
    font_id: int | None  # 기본 글꼴
    status: str  # active / suspended
    onboarding_completed: bool
    providers: list[str] = []  # 연결된 로그인 수단: kakao / google / naver
    is_new_user: bool = False  # 이번 요청에서 처음 생성된 사용자면 true


class UserUpdateRequest(BaseModel):
    """보낸 필드만 바꾼다."""

    nickname: str | None = Field(default=None, min_length=1, max_length=30)
    site_name: str | None = None  # 드루어리 닉네임 (한글 2~10자, 중복 불가)
    birth_year: int | None = None  # 출생연도
    gender: Literal["male", "female"] | None = None
    onboarding_completed: bool | None = None  # 첫 설정 화면을 마치면 프론트가 true로 바꾼다
    theme_id: int | None = None  # 기본 그림 테마. null로 보내면 해제
    font_id: int | None = None  # 기본 글꼴. null로 보내면 해제

    @field_validator("nickname")
    @classmethod
    def strip_nickname(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("닉네임은 공백만으로 만들 수 없습니다.")
        return value

    @field_validator("site_name")
    @classmethod
    def check_site_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = normalize_site_name(value)
        if not is_valid_site_name(value):
            raise ValueError(SITE_NAME_RULE)
        return value

    @field_validator("birth_year")
    @classmethod
    def check_birth_year(cls, value: int | None) -> int | None:
        if value is not None and not (1900 <= value <= date.today().year):
            raise ValueError("출생연도를 확인해 주세요.")
        return value

    @model_validator(mode="after")
    def at_least_one_field(self) -> "UserUpdateRequest":
        # theme_id와 font_id는 null(해제)도 의미 있는 값이라 보낸 것만으로 수정 대상이 된다
        if {"theme_id", "font_id"} & self.model_fields_set:
            return self
        if not any(getattr(self, f) is not None for f in self.model_fields_set):
            raise ValueError("수정할 내용이 없습니다.")
        return self


class SiteNameCheckResponse(BaseModel):
    """닉네임 사용 가능 여부. reason: INVALID_FORMAT(형식 오류) / TAKEN(이미 사용 중) / null(사용 가능)"""

    site_name: str
    available: bool
    reason: Literal["INVALID_FORMAT", "TAKEN"] | None = None
    message: str


class CloudflareCredentialsUpdate(BaseModel):
    account_id: str = Field(min_length=32, max_length=32)
    api_token: str = Field(min_length=1, max_length=4096)

    @field_validator("account_id")
    @classmethod
    def validate_account_id(cls, value: str) -> str:
        value = value.strip()
        if len(value) != 32 or any(character not in "0123456789abcdefABCDEF" for character in value):
            raise ValueError("Cloudflare Account ID는 32자리 16진수여야 합니다.")
        return value

    @field_validator("api_token")
    @classmethod
    def strip_api_token(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Cloudflare API Token을 입력해 주세요.")
        return value


class CloudflareCredentialsResponse(BaseModel):
    connected: bool
    account_id: str | None = None
