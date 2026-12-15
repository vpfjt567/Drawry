"""친구 기능 로직. friendships 한 행 = 두 사람 사이의 관계 (방향과 상관없이 한 행만, uq_friendships_pair).
- pending: requester가 addressee에게 요청한 상태 / accepted: 친구
- 거절·취소·친구 끊기는 행을 지운다 (다시 요청할 수 있게)
친구의 일기는 '수락된 친구'이면서 visibility=true 인 것만 보여 준다.
"""
import uuid
from datetime import date, datetime, timezone

from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.core.errors import AppError
from backend.app.models.diary import Diary
from backend.app.models.friendship import Friendship
from backend.app.models.user import User
from backend.app.services.notification_service import FRIEND_ACCEPTED, notify_user
from backend.app.schemas.user import is_valid_site_name, normalize_site_name
from backend.app.schemas.friends import (
    FriendRequestResponse,
    FriendResponse,
    FriendshipStatus,
    FriendUser,
    UserSearchResponse,
)


# ---------------------------------------------------------------- 공통
def _user_not_found() -> AppError:
    return AppError("USER_NOT_FOUND", "해당 닉네임의 사용자를 찾을 수 없습니다.", status_code=404)


def _friend_not_found() -> AppError:
    # 친구가 아닌 사람의 일기·정보는 '없음'으로 응답한다 (존재 여부를 알려 주지 않기 위해)
    return AppError("FRIEND_NOT_FOUND", "친구를 찾을 수 없습니다.", status_code=404)


def _find_active_user_by_site_name(db: Session, site_name: str) -> User:
    """드루어리 닉네임 정확히 일치로만 찾는다 (부분 검색은 사용자 목록 노출 위험이 있어 하지 않음).
    닉네임을 아직 정하지 않은 사용자(site_name NULL)는 검색되지 않는다."""
    site_name = normalize_site_name(site_name)
    if not is_valid_site_name(site_name):
        raise _user_not_found()
    user = db.scalar(select(User).where(User.site_name == site_name, User.status == "active"))
    if user is None:
        raise _user_not_found()
    return user


def _pair(db: Session, a: uuid.UUID, b: uuid.UUID) -> Friendship | None:
    """두 사람 사이의 관계 행 (방향 상관없이)."""
    return db.scalar(
        select(Friendship).where(
            or_(
                and_(Friendship.requester_id == a, Friendship.addressee_id == b),
                and_(Friendship.requester_id == b, Friendship.addressee_id == a),
            )
        )
    )


def _status_for(me_id: uuid.UUID, other_id: uuid.UUID, fs: Friendship | None) -> FriendshipStatus:
    if me_id == other_id:
        return "self"
    if fs is None:
        return "none"
    if fs.status == "accepted":
        return "friends"
    return "pending_sent" if fs.requester_id == me_id else "pending_received"


def _ensure_friends(db: Session, me_id: uuid.UUID, other_id: uuid.UUID) -> None:
    fs = _pair(db, me_id, other_id)
    if fs is None or fs.status != "accepted":
        raise _friend_not_found()


# ---------------------------------------------------------------- 검색
def search_by_site_name(db: Session, me: User, site_name: str) -> list[UserSearchResponse]:
    """활성 사용자의 닉네임 중 검색어가 포함된 결과를 최대 20명까지 반환한다."""
    keyword = normalize_site_name(site_name)
    if len(keyword) < 2 or not is_valid_site_name(keyword):
        return []

    targets = db.scalars(
        select(User)
        .where(User.site_name.contains(keyword, autoescape=True), User.status == "active")
        .order_by(User.site_name.asc())
        .limit(20)
    ).all()
    results = []
    for target in targets:
        fs = None if target.id == me.id else _pair(db, me.id, target.id)
        results.append(
            UserSearchResponse(
                **FriendUser.model_validate(target).model_dump(),
                friendship_status=_status_for(me.id, target.id, fs),
            )
        )
    return results


# ---------------------------------------------------------------- 요청
def send_request(db: Session, me: User, site_name: str) -> FriendRequestResponse:
    if not me.site_name:
        raise AppError("SITE_NAME_REQUIRED", "닉네임을 먼저 정해 주세요.", status_code=400)
    target = _find_active_user_by_site_name(db, site_name)
    if target.id == me.id:
        raise AppError("CANNOT_FRIEND_SELF", "나 자신에게는 친구 요청을 보낼 수 없습니다.", status_code=400)

    existing = _pair(db, me.id, target.id)
    if existing is not None:
        status = _status_for(me.id, target.id, existing)
        if status == "friends":
            raise AppError("ALREADY_FRIENDS", "이미 친구입니다.", status_code=409)
        if status == "pending_sent":
            raise AppError("REQUEST_ALREADY_SENT", "이미 친구 요청을 보냈습니다.", status_code=409)
        raise AppError(
            "REQUEST_ALREADY_RECEIVED", "상대가 이미 친구 요청을 보냈어요. 받은 요청에서 수락해 주세요.", status_code=409
        )

    fs = Friendship(requester_id=me.id, addressee_id=target.id, status="pending")
    db.add(fs)
    try:
        db.commit()
    except IntegrityError:
        # 두 사람이 동시에 요청한 경우 (uq_friendships_pair)
        db.rollback()
        raise AppError("REQUEST_ALREADY_SENT", "이미 친구 요청이 있습니다.", status_code=409)
    db.refresh(fs)
    return FriendRequestResponse(
        friendship_id=fs.id, status=fs.status, user=FriendUser.model_validate(target), created_at=fs.created_at
    )


def list_requests(db: Session, me: User, kind: str) -> list[FriendRequestResponse]:
    """kind='received': 나에게 온 요청(상대=보낸 사람) / 'sent': 내가 보낸 요청(상대=받는 사람)."""
    if kind == "received":
        mine, other = Friendship.addressee_id, Friendship.requester_id
    else:
        mine, other = Friendship.requester_id, Friendship.addressee_id
    rows = db.execute(
        select(Friendship, User)
        .join(User, User.id == other)
        .where(mine == me.id, Friendship.status == "pending")
        .order_by(Friendship.created_at.desc())
    ).all()
    return [
        FriendRequestResponse(
            friendship_id=fs.id, status=fs.status, user=FriendUser.model_validate(u), created_at=fs.created_at
        )
        for fs, u in rows
    ]


def _request_not_found() -> AppError:
    return AppError("FRIEND_REQUEST_NOT_FOUND", "친구 요청을 찾을 수 없습니다.", status_code=404)


def accept_request(db: Session, me: User, friendship_id: uuid.UUID) -> FriendRequestResponse:
    """받은 사람만 수락할 수 있다."""
    fs = db.scalar(
        select(Friendship).where(
            Friendship.id == friendship_id, Friendship.addressee_id == me.id, Friendship.status == "pending"
        )
    )
    if fs is None:
        raise _request_not_found()
    fs.status = "accepted"
    fs.accepted_at = datetime.now(timezone.utc)
    notify_user(db, fs.requester_id, me.id, FRIEND_ACCEPTED, fs.id)
    db.commit()
    requester = db.get(User, fs.requester_id)
    return FriendRequestResponse(
        friendship_id=fs.id, status=fs.status, user=FriendUser.model_validate(requester), created_at=fs.created_at
    )


def delete_request(db: Session, me: User, friendship_id: uuid.UUID) -> None:
    """받은 사람이면 거절, 보낸 사람이면 취소. 이미 친구가 된 관계는 여기서 지우지 않는다."""
    fs = db.scalar(
        select(Friendship).where(
            Friendship.id == friendship_id,
            Friendship.status == "pending",
            or_(Friendship.requester_id == me.id, Friendship.addressee_id == me.id),
        )
    )
    if fs is None:
        raise _request_not_found()
    db.delete(fs)
    db.commit()


# ---------------------------------------------------------------- 친구 목록
def list_friends(db: Session, me: User) -> list[FriendResponse]:
    """수락된 관계에서 '상대방'을 붙여 가져온다 (내가 보낸 쪽이든 받은 쪽이든)."""
    rows = db.execute(
        select(Friendship, User)
        .join(
            User,
            or_(
                and_(Friendship.requester_id == me.id, User.id == Friendship.addressee_id),
                and_(Friendship.addressee_id == me.id, User.id == Friendship.requester_id),
            ),
        )
        .where(Friendship.status == "accepted")
        .order_by(Friendship.accepted_at.desc().nulls_last())
    ).all()
    return [FriendResponse(user=FriendUser.model_validate(u), since=fs.accepted_at) for fs, u in rows]


def unfriend(db: Session, me: User, other_id: uuid.UUID) -> None:
    fs = _pair(db, me.id, other_id)
    if fs is None or fs.status != "accepted":
        raise _friend_not_found()
    db.delete(fs)
    db.commit()


def list_friend_diary_feed(db: Session, me: User, size: int = 20):
    """수락된 친구들의 공개 일기를 최신 작성 순으로 가져온다."""
    friend_ids = select(
        case(
            (Friendship.requester_id == me.id, Friendship.addressee_id),
            else_=Friendship.requester_id,
        )
    ).where(
        Friendship.status == "accepted",
        or_(Friendship.requester_id == me.id, Friendship.addressee_id == me.id),
    )
    return db.execute(
        select(Diary, User)
        .join(User, User.id == Diary.user_id)
        .where(Diary.user_id.in_(friend_ids), Diary.visibility.is_(True), Diary.status == "completed")
        .order_by(Diary.created_at.desc())
        .limit(size)
    ).all()


# ---------------------------------------------------------------- 친구의 공개 일기
def list_friend_diaries(
    db: Session,
    me: User,
    friend_id: uuid.UUID,
    date_from: date | None,
    date_to: date | None,
    page: int,
    size: int,
) -> tuple[list[Diary], int]:
    _ensure_friends(db, me.id, friend_id)
    conditions = [Diary.user_id == friend_id, Diary.visibility.is_(True), Diary.status == "completed"]
    if date_from is not None:
        conditions.append(Diary.diary_date >= date_from)
    if date_to is not None:
        conditions.append(Diary.diary_date <= date_to)
    total = db.scalar(select(func.count()).select_from(Diary).where(*conditions)) or 0
    items = db.scalars(
        select(Diary).where(*conditions).order_by(Diary.diary_date.desc()).offset((page - 1) * size).limit(size)
    ).all()
    return list(items), total


def get_friend_diary(db: Session, me: User, friend_id: uuid.UUID, diary_id: uuid.UUID) -> Diary:
    _ensure_friends(db, me.id, friend_id)
    diary = db.scalar(
        select(Diary).where(
            Diary.id == diary_id,
            Diary.user_id == friend_id,
            Diary.visibility.is_(True),
            Diary.status == "completed",
        )
    )
    if diary is None:
        raise AppError("DIARY_NOT_FOUND", "일기를 찾을 수 없습니다.", status_code=404)
    return diary
