"""사용자 조회·생성·수정·탈퇴 로직."""
import logging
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
from backend.app.models.diary import Diary
from backend.app.models.font import Font
from backend.app.models.theme import Theme
from backend.app.models.user import User
from backend.app.models.weekly_comic import WeeklyComic
from backend.app.schemas.user import (
    SITE_NAME_RULE,
    SiteNameCheckResponse,
    UserUpdateRequest,
    is_valid_site_name,
    normalize_site_name,
)

logger = logging.getLogger(__name__)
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


SOCIAL_PROVIDERS = ("kakao", "google", "naver")
PROVIDER_LABELS = {"kakao": "카카오", "google": "구글", "naver": "네이버"}


def _token_missing_error(provider: str) -> AppError:
    label = PROVIDER_LABELS[provider]
    return AppError(
        f"{provider.upper()}_UNLINK_TOKEN_MISSING",
        f"{label} 연결 해제 정보를 가져오지 못했어요. {label}로 다시 로그인한 뒤 탈퇴해 주세요.",
        status_code=400,
    )


def _unlink_kakao(access_token: str | None) -> None:
    """카카오 연결 해제 (형승 구현을 함수로 분리). 토큰이 없거나 해제에 실패하면 탈퇴를 막는다."""
    if not access_token:
        raise AppError(
            "KAKAO_UNLINK_TOKEN_MISSING",
            "카카오 연결 해제 정보를 가져오지 못했어요. 카카오로 다시 로그인한 뒤 탈퇴해 주세요.",
            status_code=400,
        )
    try:
        unlink_response = requests.post(
            "https://kapi.kakao.com/v1/user/unlink",
            headers={"Authorization": f"Bearer {access_token}"},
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


def _revoke_google(access_token: str | None) -> None:
    """구글 앱 권한(토큰) 취소. 토큰이 없거나 취소에 실패하면 탈퇴를 막는다.
    탈퇴 직전에 다시 로그인해서 받은 새 토큰을 쓰므로, 400(invalid_token)도 실패로 본다.
    """
    if not access_token:
        raise _token_missing_error("google")
    try:
        response = requests.post(
            "https://oauth2.googleapis.com/revoke",
            data={"token": access_token},
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            timeout=(5, 15),
        )
    except requests.RequestException:
        raise AppError(
            "GOOGLE_REVOKE_FAILED",
            "구글 연결을 해제하지 못했어요. 잠시 후 다시 시도해 주세요.",
            status_code=502,
        ) from None
    if response.ok:
        return
    logger.warning("구글 연결 해제 실패: status=%s", response.status_code)
    raise AppError(
        "GOOGLE_REVOKE_FAILED",
        "구글 연결을 해제하지 못했어요. 구글로 다시 로그인한 뒤 탈퇴해 주세요.",
        status_code=502,
    )


def _unlink_naver(access_token: str | None) -> None:
    """네이버 연결 해제 (네이버 토큰 삭제 API: grant_type=delete, service_provider=NAVER 필수).
    토큰이 없거나, 서버에 네이버 키가 없거나, 해제에 실패하면 탈퇴를 막는다.
    """
    if not access_token:
        raise _token_missing_error("naver")
    client_id = settings.naver_client_id.strip()
    client_secret = settings.naver_client_secret.strip()
    if not client_id or not client_secret:
        logger.error("NAVER_CLIENT_ID/SECRET 미설정: 네이버 연결 해제 불가")
        raise AppError(
            "NAVER_UNLINK_NOT_CONFIGURED",
            "지금은 네이버 연결을 해제할 수 없어요. 관리자에게 문의해 주세요.",
            status_code=500,
        )

    failed = AppError(
        "NAVER_UNLINK_FAILED",
        "네이버 연결을 해제하지 못했어요. 네이버로 다시 로그인한 뒤 탈퇴해 주세요.",
        status_code=502,
    )
    try:
        response = requests.post(
            "https://nid.naver.com/oauth2.0/token",
            data={
                "grant_type": "delete",
                "client_id": client_id,
                "client_secret": client_secret,
                "access_token": access_token,
                "service_provider": "NAVER",
            },
            timeout=(5, 15),
        )
        body = response.json()
    except (requests.RequestException, ValueError):
        raise failed from None
    # 성공 응답: {"access_token": "...", "result": "success"} / 실패: {"error": "...", "error_description": "..."}
    if not response.ok or body.get("result") != "success":
        logger.warning("네이버 연결 해제 실패: error=%s", body.get("error"))
        raise failed


def _resolve_login_provider(linked: list[str], login_provider: str | None) -> str | None:
    """이번 탈퇴 요청의 토큰이 어느 소셜 것인지 정한다.
    브라우저는 '이번에 로그인한 수단'의 토큰 하나만 가지고 있으므로, 그 수단만 연결 해제할 수 있다.
    """
    if login_provider:
        if login_provider not in linked:
            raise AppError(
                "PROVIDER_NOT_LINKED", "이 계정에 연결되지 않은 로그인 수단입니다.", status_code=400
            )
        return login_provider
    # 연결 해제 없이 탈퇴되지 않도록, 소셜 수단이 연결된 계정은 provider를 꼭 보내야 한다
    if any(provider in SOCIAL_PROVIDERS for provider in linked):
        raise AppError(
            "PROVIDER_REQUIRED", "연결을 해제할 로그인 수단(provider)을 함께 보내 주세요.", status_code=400
        )
    return None


def unlink_provider(linked: list[str], provider: str, provider_access_token: str | None) -> None:
    """탈퇴 중간 단계: 로그인 수단 하나의 연결만 해제한다 (계정은 지우지 않음).
    여러 수단이 연결된 계정은 마지막 하나를 빼고 이것으로 먼저 해제한 뒤, 마지막 수단으로 탈퇴(DELETE)한다.
    """
    provider = _resolve_login_provider(linked, provider)
    if provider == "kakao":
        _unlink_kakao(provider_access_token)
    elif provider == "google":
        _revoke_google(provider_access_token)
    elif provider == "naver":
        _unlink_naver(provider_access_token)


def _collect_user_image_paths(db: Session, user_id: uuid.UUID) -> list[str]:
    """탈퇴할 사용자의 Storage 그림 경로 (일기 그림 + 한주 만화). 외부 주소·목업 주소는 뺀다."""
    paths = list(db.scalars(select(Diary.img_url).where(Diary.user_id == user_id, Diary.img_url.is_not(None))))
    paths += list(
        db.scalars(select(WeeklyComic.img_url).where(WeeklyComic.user_id == user_id, WeeklyComic.img_url.is_not(None)))
    )
    return sorted({path for path in paths if path and not path.startswith(("http://", "https://", "data:"))})


def _delete_user_images(user_id: uuid.UUID, db_paths: list[str]) -> None:
    """계정 삭제 후 Storage 그림 정리 (실패해도 탈퇴는 완료된 상태라 예외를 올리지 않고 기록만 한다).
    - DB에 적혀 있던 그림 + 사용자 폴더(diaries/<id>/, weekly_comics/<id>/) 안의 모든 파일
      → 예전에 지운 일기·다시 생성하기 전 그림처럼 DB에서 연결이 끊긴 파일도 함께 지운다
    """
    # 순환 import 방지를 위해 여기서 불러온다
    from backend.app.services.storage_service import delete_storage_objects, list_storage_files

    paths = set(db_paths)
    for prefix in (f"diaries/{user_id}", f"weekly_comics/{user_id}"):
        try:
            paths.update(list_storage_files(prefix))
        except Exception as error:
            logger.warning("탈퇴 사용자 그림 목록 조회 실패: error=%s", type(error).__name__)
    try:
        delete_storage_objects(sorted(paths))
        logger.info("탈퇴 사용자 그림 정리 완료: total=%s", len(paths))
    except Exception as error:
        logger.error("탈퇴 사용자 그림 정리 실패: total=%s error=%s", len(paths), type(error).__name__)


def delete_account(
    db: Session,
    user_id: uuid.UUID,
    *,
    linked_providers: list[str],
    login_provider: str | None = None,
    provider_access_token: str | None = None,
) -> None:
    """회원 탈퇴 (완전 삭제).

    1) 이번에 로그인한 소셜 수단의 연결을 해제한다 (카카오: unlink / 구글: 토큰 취소 / 네이버: 토큰 삭제)
    2) 지울 그림 경로를 DB에서 미리 모은다 (계정을 지우면 일기 행이 같이 사라지므로)
    3) Supabase Auth Admin API로 로그인 계정을 삭제한다 → 외래키로 users, 일기 등이 함께 지워진다
    4) 계정 삭제가 성공한 뒤에 Storage의 그림 파일(일기 그림·한주 만화)을 지운다
       (먼저 지우면 계정 삭제가 실패했을 때 그림만 사라진 계정이 남으므로 순서를 지킨다)
    관리자 키는 서버 설정에서만 읽는다.
    """
    # 연결 해제가 성공해야만 아래 계정 삭제로 넘어간다 (실패하면 AppError로 중단)
    unlink_provider(linked_providers, login_provider, provider_access_token)
    image_paths = _collect_user_image_paths(db, user_id)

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

    # 이미 삭제된 계정(404)은 탈퇴 완료로 처리해 반복 요청에도 안전하게 한다.
    if response.status_code != 404 and not response.ok:
        raise AppError(
            "ACCOUNT_DELETE_FAILED",
            "회원 탈퇴 요청을 처리하지 못했어요. 잠시 후 다시 시도해 주세요.",
            status_code=502,
        )
    _delete_user_images(user_id, image_paths)


def normalize_providers(providers: tuple[str, ...]) -> list[str]:
    """custom:naver -> naver 처럼 화면에 보여 주기 좋은 이름으로 바꾼다."""
    return [p.removeprefix("custom:") for p in providers]
