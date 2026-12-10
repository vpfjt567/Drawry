"""친구 기능 API. 모두 로그인 필수.
- 친구 찾기는 드루어리 닉네임(site_name) 정확히 일치로만 (2026-12-09 회의). 부분 검색은 사용자 목록 노출 위험이 있어 하지 않는다
- 알림(notifications)은 MVP에서 제외: 받은 요청 목록(GET /friends/requests?type=received)으로 대신한다
"""
import uuid
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_db_user
from backend.app.api.diaries import _diary_response  # 일기 응답(서명된 image_url 포함)을 내 일기와 같은 형식으로
from backend.app.core.database import get_db
from backend.app.models.user import User
from backend.app.schemas.diaries import DiaryListResponse, DiaryResponse
from backend.app.schemas.friends import (
    FriendDiaryFeedItem,
    FriendRequestCreate,
    FriendRequestResponse,
    FriendResponse,
    UserSearchResponse,
)
from backend.app.services import friend_service

router = APIRouter(prefix="/friends", tags=["friends"])
search_router = APIRouter(prefix="/users", tags=["friends"])


# ---------------------------------------------------------------- 친구 찾기
@search_router.get("/search", response_model=UserSearchResponse)
def search_user(
    site_name: str = Query(min_length=1, max_length=20, description="드루어리 닉네임 (정확히 일치)"),
    me: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
) -> UserSearchResponse:
    """닉네임으로 사용자 찾기. 없으면 404 USER_NOT_FOUND."""
    return friend_service.search_by_site_name(db, me, site_name)


# ---------------------------------------------------------------- 친구 요청
@router.post("/requests", response_model=FriendRequestResponse, status_code=status.HTTP_201_CREATED)
def send_friend_request(
    body: FriendRequestCreate,
    me: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
) -> FriendRequestResponse:
    """친구 요청 보내기. 400 CANNOT_FRIEND_SELF / 409 ALREADY_FRIENDS, REQUEST_ALREADY_SENT, REQUEST_ALREADY_RECEIVED."""
    return friend_service.send_request(db, me, body.site_name)


@router.get("/requests", response_model=list[FriendRequestResponse])
def list_friend_requests(
    type: Literal["received", "sent"] = Query(default="received", description="received: 받은 요청 / sent: 보낸 요청"),
    me: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
) -> list[FriendRequestResponse]:
    return friend_service.list_requests(db, me, type)


@router.post("/requests/{friendship_id}/accept", response_model=FriendRequestResponse)
def accept_friend_request(
    friendship_id: uuid.UUID,
    me: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
) -> FriendRequestResponse:
    """받은 요청 수락 (받은 사람만 가능)."""
    return friend_service.accept_request(db, me, friendship_id)


@router.delete("/requests/{friendship_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_friend_request(
    friendship_id: uuid.UUID,
    me: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
) -> Response:
    """받은 사람이면 거절, 보낸 사람이면 취소."""
    friend_service.delete_request(db, me, friendship_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------- 친구 목록
@router.get("", response_model=list[FriendResponse])
def list_friends(
    me: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
) -> list[FriendResponse]:
    return friend_service.list_friends(db, me)


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def unfriend(
    user_id: uuid.UUID,
    me: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
) -> Response:
    """친구 끊기. 친구가 아니면 404 FRIEND_NOT_FOUND."""
    friend_service.unfriend(db, me, user_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------- 친구의 공개 일기
@router.get("/diaries", response_model=list[FriendDiaryFeedItem])
def list_friend_diary_feed(
    size: int = Query(default=20, ge=1, le=100),
    me: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
) -> list[FriendDiaryFeedItem]:
    """수락된 친구들의 공개 일기 피드. 비공개 일기는 DB 조건에서 제외한다."""
    rows = friend_service.list_friend_diary_feed(db, me, size)
    return [
        FriendDiaryFeedItem(
            id=diary.id,
            diary_date=diary.diary_date,
            title=diary.title,
            created_at=diary.created_at,
            author=user,
        )
        for diary, user in rows
    ]


@router.get("/{user_id}/diaries", response_model=DiaryListResponse)
def list_friend_diaries(
    user_id: uuid.UUID,
    date_from: date | None = Query(default=None, alias="from", description="시작 날짜 (포함)"),
    date_to: date | None = Query(default=None, alias="to", description="끝 날짜 (포함)"),
    page: int = Query(default=1, ge=1),
    size: int = Query(default=20, ge=1, le=100),
    me: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
) -> DiaryListResponse:
    """친구의 공개(visibility=true) 일기 목록. 친구가 아니면 404 FRIEND_NOT_FOUND."""
    items, total = friend_service.list_friend_diaries(db, me, user_id, date_from, date_to, page, size)
    return DiaryListResponse(items=[_diary_response(d) for d in items], page=page, size=size, total=total)


@router.get("/{user_id}/diaries/{diary_id}", response_model=DiaryResponse)
def read_friend_diary(
    user_id: uuid.UUID,
    diary_id: uuid.UUID,
    me: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
) -> DiaryResponse:
    """친구의 공개 일기 1개. 비공개이거나 없으면 404 DIARY_NOT_FOUND."""
    return _diary_response(friend_service.get_friend_diary(db, me, user_id, diary_id))
