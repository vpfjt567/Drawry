"""사용자 조회·생성·수정·탈퇴 로직."""
import secrets
import string
import uuid

import requests
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.errors import AppError

from backend.app.core.security import AuthUser
from backend.app.models.font import Font
from backend.app.models.theme import Theme
from backend.app.models.user import User
from backend.app.schemas.user import (
    SITE_NAME_RULE,
    SiteNameCheckResponse,
    UserUpdateRequest,
    is_valid_site_name,
    normalize_site_name,
)

DEFAULT_NICKNAME = "드루어리 사용자"
NICKNAME_MAX_LENGTH = 30
USER_CODE_ALPHABET = string.ascii_uppercase + string.digits
USER_CODE_LENGTH = 6


def _new_user_code(db: Session) -> str:
    """겹치지 않는 친구 코드를 만든다 (36^6 ≈ 21억 가지라 거의 겹치지 않지만 한 번 확인한다)."""
    for _ in range(5):
        code = "".join(secrets.choice(USER_CODE_ALPHABET) for _ in range(USER_CODE_LENGTH))
        if db.scalar(select(User.id).where(User.user_code == code)) is None:
            return code
    raise RuntimeError("친구 코드 생성에 실패했습니다.")


def _pick(metadata: dict, *keys: str) -> str | None:
    """카카오·구글마다 이름이 다른 필드 중 처음으로 값이 있는 것을 고른다."""
    for key in keys:
        value = metadata.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def _secure_url(url: str | None) -> str | None:
    """카카오는 프로필 사진을 http로 줄 때가 있다. https 사이트에서 막히지 않도록 https로 바꾼다."""
    if url and url.startswith("http://"):
        return "https://" + url[len("http://"):]
    return url


def get_or_create_user(db: Session, auth_user: AuthUser) -> tuple[User, bool]:
    """첫 로그인이면 users 행을 만든다. (user, 새로 만들었는지) 를 돌려준다."""
    user = db.get(User, auth_user.id)
    if user is not None:
        return user, False

    meta = auth_user.metadata
    nickname = _pick(meta, "name", "full_name", "nickname", "preferred_username") or DEFAULT_NICKNAME
    user = User(
        id=auth_user.id,
        nickname=nickname[:NICKNAME_MAX_LENGTH],
        user_code=_new_user_code(db),
        email=auth_user.email,
        profile_image_url=_secure_url(_pick(meta, "avatar_url", "picture", "profile_image")),
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        # 1) 같은 사용자의 첫 요청 두 개가 동시에 들어와 이미 만들어진 경우 -> 그 행을 쓴다
        existing = db.get(User, auth_user.id)
        if existing is not None:
            return existing, False
        # 2) 탈퇴해서 auth.users가 지워졌는데, 아직 만료 전인 토큰으로 요청한 경우 (외래키 위반)
        raise AppError("ACCOUNT_DELETED", "탈퇴한 계정입니다. 다시 로그인해 주세요.", status_code=401)
    db.refresh(user)
    return user, True


def _site_name_taken(db: Session, site_name: str, exclude_user_id: uuid.UUID | None = None) -> bool:
    query = select(User.id).where(User.site_name == site_name)
    if exclude_user_id is not None:
        query = query.where(User.id != exclude_user_id)
    return db.scalar(query) is not None


def _site_name_taken_error() -> AppError:
    return AppError("SITE_NAME_TAKEN", "이미 사용 중인 닉네임이에요.", status_code=409)


def check_site_name(db: Session, user: User, name: str) -> SiteNameCheckResponse:
    """가입·마이페이지 화면의 중복 확인. 지금 내가 쓰는 닉네임이면 사용 가능으로 본다."""
    name = normalize_site_name(name)
    if not is_valid_site_name(name):
        return SiteNameCheckResponse(site_name=name, available=False, reason="INVALID_FORMAT", message=SITE_NAME_RULE)
    if _site_name_taken(db, name, exclude_user_id=user.id):
        return SiteNameCheckResponse(site_name=name, available=False, reason="TAKEN", message="이미 사용 중인 닉네임이에요.")
    return SiteNameCheckResponse(site_name=name, available=True, message="사용할 수 있는 닉네임이에요.")


def update_me(db: Session, user: User, body: UserUpdateRequest) -> User:
    """보낸 필드만 바꾼다."""
    if body.nickname is not None:
        user.nickname = body.nickname
    if body.site_name is not None and body.site_name != user.site_name:
        if _site_name_taken(db, body.site_name, exclude_user_id=user.id):
            raise _site_name_taken_error()
        user.site_name = body.site_name
    if body.birth_year is not None:
        user.birth_year = body.birth_year
    if body.gender is not None:
        user.gender = body.gender
    if body.onboarding_completed is not None:
        # 가입 설정 완료는 닉네임·출생연도·성별이 모두 있어야 한다
        if body.onboarding_completed and not (user.site_name and user.birth_year and user.gender):
            raise AppError(
                "ONBOARDING_INCOMPLETE", "닉네임, 출생연도, 성별을 모두 입력해 주세요.", status_code=400
            )
        user.onboarding_completed = body.onboarding_completed
    if "theme_id" in body.model_fields_set:
        if body.theme_id is not None and db.get(Theme, body.theme_id) is None:
            raise AppError("THEME_NOT_FOUND", "존재하지 않는 테마입니다.", status_code=400)
        user.theme_id = body.theme_id
    if "font_id" in body.model_fields_set:
        if body.font_id is not None and db.get(Font, body.font_id) is None:
            raise AppError("FONT_NOT_FOUND", "존재하지 않는 글꼴입니다.", status_code=400)
        user.font_id = body.font_id
    try:
        db.commit()
    except IntegrityError:
        # 중복 확인과 저장 사이에 다른 사람이 같은 닉네임을 먼저 저장한 경우 (uq_users_site_name)
        db.rollback()
        raise _site_name_taken_error()
    db.refresh(user)
    return user


def delete_account(
    user_id: uuid.UUID,
    *,
    kakao_access_token: str | None = None,
    kakao_linked: bool = False,
) -> None:
    """회원 탈퇴 (완전 삭제).

    카카오 계정이면 먼저 카카오 연결을 해제한 뒤 Supabase Auth Admin API로
    로그인 계정을 삭제한다. 관리자 키는 서버 설정에서만 읽는다.
    TODO: 그림 기능이 생기면 Storage의 이미지 파일도 여기서 먼저 지울 것.
    """
    if kakao_linked:
        if not kakao_access_token:
            raise AppError(
                "KAKAO_UNLINK_TOKEN_MISSING",
                "카카오 연결 해제 정보를 가져오지 못했어요. 카카오로 다시 로그인한 뒤 탈퇴해 주세요.",
                status_code=400,
            )
        try:
            unlink_response = requests.post(
                "https://kapi.kakao.com/v1/user/unlink",
                headers={"Authorization": f"Bearer {kakao_access_token}"},
                timeout=(5, 15),
            )
        except requests.RequestException:
            raise AppError(
                "KAKAO_UNLINK_FAILED",
                "카카오 연결을 해제하지 못했어요. 잠시 후 다시 시도해 주세요.",
                status_code=502,
            ) from None
        if not unlink_response.ok:
            raise AppError(
                "KAKAO_UNLINK_FAILED",
                "카카오 연결을 해제하지 못했어요. 다시 로그인한 뒤 재시도해 주세요.",
                status_code=502,
            )

    supabase_url = settings.supabase_url.rstrip("/")
    service_key = settings.supabase_service_role_key.strip()
    if not supabase_url or not service_key:
        raise AppError(
            "ACCOUNT_DELETE_NOT_CONFIGURED",
            "회원 탈퇴 설정이 완료되지 않았어요. 관리자에게 문의해 주세요.",
            status_code=503,
        )

    try:
        response = requests.delete(
            f"{supabase_url}/auth/v1/admin/users/{user_id}",
            headers={"apikey": service_key, "Authorization": f"Bearer {service_key}"},
            timeout=(5, 20),
        )
    except requests.RequestException:
        raise AppError(
            "ACCOUNT_DELETE_FAILED",
            "회원 탈퇴 요청을 처리하지 못했어요. 잠시 후 다시 시도해 주세요.",
            status_code=502,
        ) from None

    # 이미 삭제된 계정은 탈퇴 완료로 처리해 반복 요청에도 안전하게 한다.
    if response.status_code == 404:
        return
    if not response.ok:
        raise AppError(
            "ACCOUNT_DELETE_FAILED",
            "회원 탈퇴 요청을 처리하지 못했어요. 잠시 후 다시 시도해 주세요.",
            status_code=502,
        )


def normalize_providers(providers: tuple[str, ...]) -> list[str]:
    """custom:naver -> naver 처럼 화면에 보여 주기 좋은 이름으로 바꾼다."""
    return [p.removeprefix("custom:") for p in providers]
