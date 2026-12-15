"""내 정보 API. 모든 엔드포인트는 로그인 필수."""
from typing import Literal

from pydantic import BaseModel, Field
from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.core.security import AuthUser, get_current_user
from backend.app.models.user import User
from backend.app.schemas.user import SiteNameCheckResponse, UserResponse, UserUpdateRequest
from backend.app.services import user_service

router = APIRouter(prefix="/users", tags=["users"])


class DeleteMeRequest(BaseModel):
    # 이번에 로그인한 소셜 수단과 그 토큰 (브라우저 세션의 provider_token). 그 수단의 연결만 해제할 수 있다
    provider: Literal["kakao", "google", "naver"] | None = None
    provider_access_token: str | None = Field(default=None, min_length=1, max_length=8192)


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
    """보낸 필드만 바뀐다: site_name(닉네임), birth_year, gender, onboarding_completed, theme_id, font_id.
    닉네임 중복이면 409 SITE_NAME_TAKEN, 셋 중 하나라도 없이 가입 완료하면 400 ONBOARDING_INCOMPLETE."""
    user, _ = user_service.get_or_create_user(db, auth_user)
    user = user_service.update_me(db, user, body)
    return _to_response(user, auth_user)


@router.get("/site-name/check", response_model=SiteNameCheckResponse)
def check_site_name(
    name: str = Query(min_length=1, max_length=20, description="확인할 닉네임"),
    auth_user: AuthUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SiteNameCheckResponse:
    """닉네임 형식·중복 확인 (가입 화면, 마이페이지 변경). 항상 200으로 available을 알려 준다."""
    user, _ = user_service.get_or_create_user(db, auth_user)
    return user_service.check_site_name(db, user, name)


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
def delete_me(
    body: DeleteMeRequest,
    auth_user: AuthUser = Depends(get_current_user),
) -> Response:
    """회원 탈퇴. 이번에 로그인한 소셜 수단의 연결을 해제한 뒤 로그인 계정과 앱 데이터를 삭제한다."""
    user_service.delete_account(
        auth_user.id,
        linked_providers=user_service.normalize_providers(auth_user.providers),
        login_provider=body.provider,
        provider_access_token=body.provider_access_token,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
