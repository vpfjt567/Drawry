"""친구 소식 notifications 저장·조회·읽음 처리."""
import uuid

from sqlalchemy import case, or_, select
from sqlalchemy.orm import Session

from backend.app.core.errors import AppError
from backend.app.models.diary import Diary
from backend.app.models.friendship import Friendship
from backend.app.models.notification import Notification
from backend.app.models.user import User
from backend.app.models.weekly_comic import WeeklyComic
from backend.app.schemas.notifications import FriendNewsNotificationResponse

DIARY = "diary"
COMIC = "weekly_comic"
FRIEND_ACCEPTED = "friend_accepted"
FRIEND_NEWS_TYPES = (DIARY, COMIC, FRIEND_ACCEPTED)


def notify_accepted_friends(
    db: Session,
    sender_id: uuid.UUID,
    notification_type: str,
    related_id: uuid.UUID,
) -> None:
    """수락된 친구 모두에게 같은 소식을 알림으로 기록한다."""
    recipient_ids = db.scalars(
        select(
            case(
                (Friendship.requester_id == sender_id, Friendship.addressee_id),
                else_=Friendship.requester_id,
            )
        ).where(
            Friendship.status == "accepted",
            or_(Friendship.requester_id == sender_id, Friendship.addressee_id == sender_id),
        )
    ).all()
    db.add_all(
        [
            Notification(
                user_id=recipient_id,
                sender_id=sender_id,
                type=notification_type,
                related_id=related_id,
            )
            for recipient_id in recipient_ids
        ]
    )


def notify_user(
    db: Session,
    recipient_id: uuid.UUID,
    sender_id: uuid.UUID,
    notification_type: str,
    related_id: uuid.UUID,
) -> None:
    db.add(
        Notification(
            user_id=recipient_id,
            sender_id=sender_id,
            type=notification_type,
            related_id=related_id,
        )
    )


def _accepted_friend_ids(db: Session, user_id: uuid.UUID) -> set[uuid.UUID]:
    return set(
        db.scalars(
            select(
                case(
                    (Friendship.requester_id == user_id, Friendship.addressee_id),
                    else_=Friendship.requester_id,
                )
            ).where(
                Friendship.status == "accepted",
                or_(Friendship.requester_id == user_id, Friendship.addressee_id == user_id),
            )
        ).all()
    )


def list_unread_friend_news(
    db: Session,
    user_id: uuid.UUID,
    limit: int = 100,
) -> list[FriendNewsNotificationResponse]:
    """읽지 않은 소식만 가져오며 현재 친구가 아닌 발신자의 소식은 숨긴다."""
    rows = db.execute(
        select(Notification, User)
        .join(User, User.id == Notification.sender_id)
        .where(
            Notification.user_id == user_id,
            Notification.is_read.is_(False),
            Notification.type.in_(FRIEND_NEWS_TYPES),
        )
        .order_by(Notification.created_at.desc(), Notification.id.desc())
        .limit(limit)
    ).all()
    if not rows:
        return []

    friend_ids = _accepted_friend_ids(db, user_id)
    diary_ids = [notification.related_id for notification, _ in rows if notification.type == DIARY and notification.related_id]
    comic_ids = [notification.related_id for notification, _ in rows if notification.type == COMIC and notification.related_id]
    diaries = {
        diary.id: diary
        for diary in db.scalars(select(Diary).where(Diary.id.in_(diary_ids))).all()
    } if diary_ids else {}
    comics = {
        comic.id: comic
        for comic in db.scalars(select(WeeklyComic).where(WeeklyComic.id.in_(comic_ids))).all()
    } if comic_ids else {}

    items = []
    for notification, sender in rows:
        if sender.id not in friend_ids:
            continue
        common = {
            "notification_id": notification.id,
            "author_id": sender.id,
            "name": sender.site_name or "친구",
            "created_at": notification.created_at,
        }
        if notification.type == DIARY:
            diary = diaries.get(notification.related_id)
            if diary is None or not diary.visibility or diary.status != "completed":
                continue
            items.append(FriendNewsNotificationResponse(
                **common,
                id=diary.id,
                type="diary",
                title=diary.title or "새 일기를 썼어요",
                diary_date=diary.diary_date,
            ))
        elif notification.type == COMIC:
            comic = comics.get(notification.related_id)
            if comic is None or not comic.visibility:
                continue
            items.append(FriendNewsNotificationResponse(
                **common,
                id=comic.id,
                type="comic",
                title="한주 만화가 완성됐어요",
                week_start_date=comic.start_date,
            ))
        else:
            items.append(FriendNewsNotificationResponse(
                **common,
                id=notification.related_id or notification.id,
                type="friend",
                title="친구 요청을 수락했어요",
            ))
    return items


def mark_friend_news_read(db: Session, user_id: uuid.UUID, notification_id: uuid.UUID) -> None:
    notification = db.scalar(
        select(Notification).where(
            Notification.id == notification_id,
            Notification.user_id == user_id,
            Notification.type.in_(FRIEND_NEWS_TYPES),
        )
    )
    if notification is None:
        raise AppError("NOTIFICATION_NOT_FOUND", "친구 소식을 찾을 수 없습니다.", 404)
    if not notification.is_read:
        notification.is_read = True
        db.commit()
