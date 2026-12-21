"""내 정보 API. 모든 엔드포인트는 로그인 필수."""
from typing import Literal

from pydantic import BaseModel, Field
from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.core.security import AuthUser, get_current_user
from backend.app.models.user import User
from backend.app.schemas.user import (
    CloudflareCredentialsResponse,
    CloudflareCredentialsUpdate,
    SiteNameCheckResponse,
    UserResponse,
    UserUpdateRequest,
)
from backend.app.services import user_service
from backend.app.services import user_cloudflare_credentials

router = APIRouter(prefix="/users", tags=["users"])


class DeleteMeRequest(BaseModel):
    # 이번에 로그인한 소셜 수단과 그 토큰 (브라우저 세션의 provider_token). 그 수단의 연결만 해제할 수 있다
    provider: Literal["kakao", "google", "naver"] | None = None
    provider_access_token: str | None = Field(default=None, min_length=1, max_length=8192)


class UnlinkProviderRequest(BaseModel):
    # 탈퇴 직전 다시 로그인해서 받은 소셜 토큰 (브라우저 세션의 provider_token)
    provider: Literal["kakao", "google", "naver"]
    provider_access_token: str = Field(min_length=1, max_length=8192)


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


@router.get("/me/cloudflare-credentials", response_model=CloudflareCredentialsResponse)
def read_cloudflare_credentials(
    auth_user: AuthUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CloudflareCredentialsResponse:
    """Return connection status only; never return the stored token."""
    user_service.get_or_create_user(db, auth_user)
    record = user_cloudflare_credentials.get_connection(db, auth_user.id)
    return CloudflareCredentialsResponse(
        connected=record is not None,
        account_id=record.account_id if record else None,
    )


@router.put("/me/cloudflare-credentials", response_model=CloudflareCredentialsResponse)
def save_cloudflare_credentials(
    body: CloudflareCredentialsUpdate,
    auth_user: AuthUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CloudflareCredentialsResponse:
    """Encrypt and replace the signed-in user's Workers AI token."""
    user_service.get_or_create_user(db, auth_user)
    user_cloudflare_credentials.save_credentials(db, auth_user.id, body.account_id, body.api_token)
    return CloudflareCredentialsResponse(connected=True, account_id=body.account_id)


@router.delete("/me/cloudflare-credentials", status_code=status.HTTP_204_NO_CONTENT)
def remove_cloudflare_credentials(
    auth_user: AuthUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    user_service.get_or_create_user(db, auth_user)
    user_cloudflare_credentials.delete_credentials(db, auth_user.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/me/unlink", status_code=status.HTTP_204_NO_CONTENT)
def unlink_me(
    body: UnlinkProviderRequest,
    auth_user: AuthUser = Depends(get_current_user),
) -> Response:
    """탈퇴 중간 단계: 로그인 수단 하나의 연결만 해제한다 (계정·데이터는 그대로).
    여러 소셜이 연결된 계정은 마지막 수단을 뺀 나머지를 이것으로 먼저 해제하고, 마지막 수단으로 DELETE /users/me를 부른다.
    """
    user_service.unlink_provider(
        user_service.normalize_providers(auth_user.providers),
        body.provider,
        body.provider_access_token,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
def delete_me(
    body: DeleteMeRequest,
    auth_user: AuthUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """회원 탈퇴. provider(방금 다시 로그인한 수단)의 연결을 해제하고, 성공해야만 로그인 계정과 앱 데이터를 삭제한다."""
    user_service.delete_account(
        db,
        auth_user.id,
        linked_providers=user_service.normalize_providers(auth_user.providers),
        login_provider=body.provider,
        provider_access_token=body.provider_access_token,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
