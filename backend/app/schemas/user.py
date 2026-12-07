"""/users/me 요청·응답 형식."""
import uuid

from pydantic import BaseModel, ConfigDict, Field, field_validator


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    nickname: str
    email: str | None
    profile_image_url: str | None
    is_new_user: bool = False  # 이번 요청에서 처음 생성된 사용자면 true (프론트가 첫 설정 화면으로 보냄)


class UserUpdateRequest(BaseModel):
    nickname: str = Field(min_length=1, max_length=30)

    @field_validator("nickname")
    @classmethod
    def strip_nickname(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("닉네임은 공백만으로 만들 수 없습니다.")
        return value
