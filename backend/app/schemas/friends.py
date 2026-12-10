"""친구 기능 요청·응답 형식."""
import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

# 검색 결과에서 나와 상대의 관계 (프론트는 이 값으로 버튼을 바꾼다)
FriendshipStatus = Literal["none", "pending_sent", "pending_received", "friends", "self"]


class FriendUser(BaseModel):
    """다른 사용자에게 보여 줘도 되는 최소 정보 (이메일 등은 넣지 않는다)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    site_name: str | None  # 드루어리 닉네임 (가입 설정 전이면 null일 수 있음)
    profile_image_url: str | None


class UserSearchResponse(FriendUser):
    friendship_status: FriendshipStatus


class FriendRequestCreate(BaseModel):
    site_name: str = Field(min_length=1, max_length=20, description="상대의 드루어리 닉네임 (정확히 일치)")


class FriendRequestResponse(BaseModel):
    friendship_id: uuid.UUID
    status: Literal["pending", "accepted"]
    user: FriendUser  # 받은 요청이면 보낸 사람, 보낸 요청이면 받는 사람
    created_at: datetime


class FriendResponse(BaseModel):
    user: FriendUser
    since: datetime | None  # 친구가 된(수락된) 시각


class FriendDiaryFeedItem(BaseModel):
    id: uuid.UUID
    diary_date: date
    title: str | None
    created_at: datetime
    author: FriendUser
