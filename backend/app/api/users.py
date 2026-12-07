"""내 정보 API. 모든 엔드포인트는 로그인 필수."""
from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.core.security import AuthUser, get_current_user
from backend.app.models.user import User
from backend.app.schemas.user import UserResponse, UserUpdateRequest
from backend.app.services import user_service

router = APIRouter(prefix="/users", tags=["users"])


def _to_response(user: User, auth_user: AuthUser, is_new_user: bool = False) -> UserResponse:
    return UserResponse.model_validate(user).model_copy(
        update={
            "providers": user_service.normalize_providers(auth_user.providers),
            "is_new_user": is_new_user,
        }
    )


@router.get("/me", response_model=UserResponse)
def read_me(
    auth_user: AuthUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserResponse:
    """내 프로필 조회. 첫 로그인이면 users 행을 만들고 is_new_user=true로 응답한다."""
    user, created = user_service.get_or_create_user(db, auth_user)
    return _to_response(user, auth_user, is_new_user=created)


@router.patch("/me", response_model=UserResponse)
def update_me(
    body: UserUpdateRequest,
    auth_user: AuthUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserResponse:
    """닉네임, 첫 설정 완료 여부, 기본 테마 수정. 보낸 필드만 바뀐다."""
    user, _ = user_service.get_or_create_user(db, auth_user)
    user = user_service.update_me(db, user, body)
    return _to_response(user, auth_user)


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
def delete_me(
    auth_user: AuthUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """회원 탈퇴. 로그인 계정, 프로필, 일기가 모두 영구 삭제된다 (되돌릴 수 없음)."""
    user_service.delete_account(db, auth_user.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
