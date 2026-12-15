"""친구 소식 알림 API."""
import uuid

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_db_user
from backend.app.core.database import get_db
from backend.app.models.user import User
from backend.app.schemas.notifications import FriendNewsNotificationResponse
from backend.app.services import notification_service

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("/friend-news", response_model=list[FriendNewsNotificationResponse])
def list_friend_news(
    limit: int = Query(default=100, ge=1, le=100),
    user: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
) -> list[FriendNewsNotificationResponse]:
    return notification_service.list_unread_friend_news(db, user.id, limit)


@router.patch("/{notification_id}/read", status_code=status.HTTP_204_NO_CONTENT)
def mark_friend_news_read(
    notification_id: uuid.UUID,
    user: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
) -> Response:
    notification_service.mark_friend_news_read(db, user.id, notification_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
