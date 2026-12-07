"""여러 라우터에서 같이 쓰는 의존성."""
from fastapi import Depends
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.core.security import AuthUser, get_current_user
from backend.app.models.user import User
from backend.app.services import user_service


def get_current_db_user(
    auth_user: AuthUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> User:
    """로그인 사용자의 users 행. /users/me를 아직 안 불렀어도 여기서 만들어 준다 (일기 FK 때문)."""
    user, _ = user_service.get_or_create_user(db, auth_user)
    return user
