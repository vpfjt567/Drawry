"""Supabase 로그인 토큰(JWT) 검증.

프론트는 Supabase로 로그인해서 받은 access token을 Authorization: Bearer <토큰> 으로 보낸다.
백엔드는 Supabase 공개 키(JWKS, ES256)로 서명을 검증하고, 토큰 안의 sub(사용자 id)를 꺼낸다.
토큰 값 자체는 로그에 남기지 않는다.
"""
import logging
from dataclasses import dataclass
from functools import lru_cache
from uuid import UUID

import jwt
from fastapi import Depends
from jwt import PyJWKClient
from jwt.exceptions import ExpiredSignatureError, InvalidTokenError, PyJWKClientError
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient
from jwt.exceptions import ExpiredSignatureError, InvalidTokenError, PyJWKClientError

from backend.app.core.config import settings
from backend.app.core.errors import AppError

logger = logging.getLogger(__name__)

# auto_error=False: 헤더가 없을 때 FastAPI 기본 에러 대신 우리 에러 형식으로 응답하기 위해
bearer_scheme = HTTPBearer(auto_error=False)

ALLOWED_ALGORITHMS = ["ES256", "RS256"]


@dataclass(frozen=True)
class AuthUser:
    """토큰에서 꺼낸 로그인 사용자 정보."""

    id: UUID
    email: str | None
    provider: str | None  # 처음 가입한 로그인 수단
    providers: tuple[str, ...]  # 연결된 모든 로그인 수단 (예: kakao, google, custom:naver)
    metadata: dict  # 카카오·구글이 준 프로필 (닉네임, 사진 등)


@lru_cache
def _jwk_client() -> PyJWKClient:
    # 공개 키를 한 번 받아 오면 캐시해서 요청마다 Supabase를 호출하지 않는다
    return PyJWKClient(settings.jwks_url, cache_keys=True)


def _unauthorized(message: str = "로그인이 필요합니다.") -> AppError:
    return AppError("UNAUTHORIZED", message, status_code=401)


def verify_token(token: str) -> dict:
    """토큰 서명·만료·발급자·대상을 검증하고 payload(claims)를 돌려준다."""
    try:
        signing_key = _jwk_client().get_signing_key_from_jwt(token)
        return jwt.decode(
            token,
            signing_key.key,
            algorithms=ALLOWED_ALGORITHMS,
            audience=settings.jwt_audience,
            issuer=settings.jwt_issuer,
        )
    except ExpiredSignatureError:
        raise _unauthorized("로그인이 만료되었습니다. 다시 로그인해 주세요.")
    except PyJWKClientError:
        # 공개 키를 못 받아 온 경우 (SUPABASE_URL 오타, 네트워크 문제 등)
        logger.exception("Supabase JWKS 조회 실패")
        raise _unauthorized()
    except InvalidTokenError as exc:
        logger.info("토큰 검증 실패: %s", type(exc).__name__)
        raise _unauthorized()


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> AuthUser:
    """FastAPI 의존성: 로그인이 필요한 API에 user: AuthUser = Depends(get_current_user) 로 붙인다."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise _unauthorized()

    claims = verify_token(credentials.credentials)
    try:
        user_id = UUID(claims["sub"])
    except (KeyError, ValueError):
        raise _unauthorized()

    app_metadata = claims.get("app_metadata") or {}
    return AuthUser(
        id=user_id,
        email=claims.get("email") or None,
        provider=app_metadata.get("provider"),
        providers=tuple(app_metadata.get("providers") or ()),
        metadata=claims.get("user_metadata") or {},
    )
