"""내 정보 API. 모든 엔드포인트는 로그인 필수."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.core.security import AuthUser, get_current_user
from backend.app.schemas.user import UserResponse, UserUpdateRequest
from backend.app.services import user_service

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=UserResponse)
def read_me(
    auth_user: AuthUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserResponse:
    """내 프로필 조회. 첫 로그인이면 users 행을 만들고 is_new_user=true로 응답한다."""
    user, created = user_service.get_or_create_user(db, auth_user)
    return UserResponse.model_validate(user).model_copy(update={"is_new_user": created})


@router.patch("/me", response_model=UserResponse)
def update_me(
    body: UserUpdateRequest,
    auth_user: AuthUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserResponse:
    """닉네임 수정."""
    user, _ = user_service.get_or_create_user(db, auth_user)
    user = user_service.update_nickname(db, user, body.nickname)
    return UserResponse.model_validate(user)
