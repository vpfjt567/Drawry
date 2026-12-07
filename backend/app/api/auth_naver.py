"""네이버 로그인 보조 API.

네이버의 사용자 정보 응답은 {"resultcode": "00", "response": {...}} 처럼 한 겹 감싸져 있어서
Supabase 커스텀 OAuth2 제공자가 email·id를 찾지 못한다.
그래서 Supabase의 Userinfo URL을 이 API로 지정하고, 여기서 네이버 응답을 펼쳐서 돌려준다.

호출 흐름: Supabase 서버 → (Bearer 네이버 access token) → 이 API → 네이버 /v1/nid/me
- 토큰과 사용자 정보(이메일 등)는 로그에 남기지 않는다.
- Supabase 서버가 호출하므로 개발 중에는 터널(공개 주소)이 필요하다.
"""
import json
import logging
import urllib.error
import urllib.request

from fastapi import APIRouter, Header

from backend.app.core.errors import AppError

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth/naver", tags=["auth"])

NAVER_USERINFO_URL = "https://openapi.naver.com/v1/nid/me"
TIMEOUT_SECONDS = 5


def _fetch_naver_profile(authorization: str) -> dict:
    request = urllib.request.Request(NAVER_USERINFO_URL, headers={"Authorization": authorization})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        logger.info("네이버 사용자 정보 조회 실패: HTTP %s", exc.code)
        raise AppError("NAVER_TOKEN_INVALID", "네이버 토큰이 유효하지 않습니다.", status_code=401)
    except (urllib.error.URLError, TimeoutError):
        logger.exception("네이버 사용자 정보 서버 연결 실패")
        raise AppError("NAVER_UNAVAILABLE", "네이버 서버에 연결할 수 없습니다.", status_code=502)


@router.get("/userinfo")
def naver_userinfo(authorization: str | None = Header(default=None)) -> dict:
    """Supabase가 호출하는 사용자 정보 API. 네이버 응답을 OIDC 표준에 가까운 평평한 형태로 바꾼다."""
    if not authorization or not authorization.lower().startswith("bearer "):
        raise AppError("UNAUTHORIZED", "Authorization 헤더가 필요합니다.", status_code=401)

    data = _fetch_naver_profile(authorization)
    if data.get("resultcode") != "00" or not isinstance(data.get("response"), dict):
        raise AppError("NAVER_TOKEN_INVALID", "네이버 사용자 정보를 가져오지 못했습니다.", status_code=401)

    profile = data["response"]
    naver_id = profile.get("id")
    if not naver_id:
        raise AppError("NAVER_PROFILE_INVALID", "네이버 사용자 ID가 없습니다.", status_code=502)

    nickname = profile.get("nickname") or profile.get("name")
    picture = profile.get("profile_image")
    # Supabase가 어떤 필드 이름을 읽는지 문서에 없어서, 흔히 쓰는 이름을 모두 담아 보낸다
    return {
        "sub": naver_id,
        "id": naver_id,
        "email": profile.get("email"),
        # 네이버 '연락처 이메일'은 소유 확인 여부를 알 수 없으므로, 다른 계정과 자동 연결되지 않게 false로 둔다
        "email_verified": False,
        "name": nickname,
        "nickname": nickname,
        "preferred_username": nickname,
        "picture": picture,
        "avatar_url": picture,
    }
