"""/users/me 요청·응답 형식."""
import uuid

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    nickname: str
    user_code: str  # 친구 검색용 코드
    email: str | None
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

    @model_validator(mode="after")
    def at_least_one_field(self) -> "UserUpdateRequest":
        # theme_id와 font_id는 null(해제)도 의미 있는 값이라 보낸 것만으로 수정 대상이 된다
        if {"theme_id", "font_id"} & self.model_fields_set:
            return self
        if not any(getattr(self, f) is not None for f in self.model_fields_set):
            raise ValueError("수정할 내용이 없습니다.")
        return self
