"""친구 소식 알림 응답 형식."""
import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel


class FriendNewsNotificationResponse(BaseModel):
    notification_id: uuid.UUID
    id: uuid.UUID
    type: Literal["diary", "comic", "friend"]
    author_id: uuid.UUID
    name: str
    title: str
    created_at: datetime
    diary_date: date | None = None
    week_start_date: date | None = None
