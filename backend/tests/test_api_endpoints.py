"""API 엔드포인트 테스트 (2026-12-22, 신정욱).

FastAPI TestClient로 실제 HTTP 요청을 보내 라우팅·인증·입력 검증·에러 형식·권한을 확인한다.
실제 DB·Supabase·OpenAI·Cloudflare는 부르지 않는다.
- 로그인: get_current_user / get_current_db_user 의존성을 가짜 사용자로 바꾼다.
- DB: get_db를 MagicMock으로 바꾸고, 서비스 함수는 monkeypatch로 필요한 결과만 돌려준다.
실행 (루트에서): python -m pytest backend/tests/test_api_endpoints.py -q
"""
import uuid
from datetime import date, datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from backend.app.api import diaries as diaries_api
from backend.app.api import friends as friends_api
from backend.app.api import users as users_api
from backend.app.api.deps import get_current_db_user
from backend.app.core.database import get_db
from backend.app.core.errors import AppError
from backend.app.core.security import AuthUser, get_current_user
from backend.app.main import app
from backend.app.services import diary_service, friend_service

ME_ID = uuid.UUID("11111111-1111-1111-1111-111111111111")
OTHER_ID = uuid.UUID("22222222-2222-2222-2222-222222222222")
NOW = datetime(2026, 12, 22, 9, 0, tzinfo=timezone.utc)


def _user(user_id=ME_ID, site_name="이류", **extra):
    data = dict(
        id=user_id,
        nickname="신정욱",
        site_name=site_name,
        user_code="ABC123",
        email="me@example.com",
        birth_year=1997,
        gender="male",
        profile_image_url=None,
        theme_id=None,
        font_id=None,
        status="active",
        onboarding_completed=True,
    )
    data.update(extra)
    return SimpleNamespace(**data)


def _diary(user_id=ME_ID, **extra):
    data = dict(
        id=uuid.uuid4(),
        user_id=user_id,
        diary_date=date(2026, 12, 22),
        title="첫눈 오던 날",
        content="퇴근길에 첫눈이 내렸다.",
        visibility=False,
        status="completed",
        font_id=None,
        font_family=None,
        img_url=None,
        created_at=NOW,
        updated_at=NOW,
    )
    data.update(extra)
    return SimpleNamespace(**data)


@pytest.fixture
def db():
    return MagicMock()


@pytest.fixture
def client(db):
    """로그인한 상태의 클라이언트 (가짜 사용자 + 가짜 DB)."""
    me = _user()
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_current_user] = lambda: AuthUser(
        id=ME_ID, email=me.email, provider="naver", providers=("naver",), metadata={}
    )
    app.dependency_overrides[get_current_db_user] = lambda: me
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def anon_client(db):
    """로그인하지 않은 클라이언트 (DB만 가짜, 인증은 실제 코드)."""
    app.dependency_overrides[get_db] = lambda: db
    yield TestClient(app)
    app.dependency_overrides.clear()


def _assert_error(response, status_code, code):
    """에러 응답 형식 통일 확인: {"error": {"code": ..., "message": ...}}"""
    assert response.status_code == status_code
    body = response.json()
    assert set(body) == {"error"}
    assert body["error"]["code"] == code
    assert isinstance(body["error"]["message"], str) and body["error"]["message"]


# ------------------------------------------------------------------ 서버 상태
def test_root_says_api_is_ready(anon_client):
    response = anon_client.get("/")
    assert response.status_code == 200
    assert response.json() == {"message": "AI-Diary API is ready"}


def test_health_check_needs_no_login(anon_client):
    response = anon_client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_unknown_path_uses_common_error_format(anon_client):
    _assert_error(anon_client.get("/api/v1/없는-주소"), 404, "HTTP_ERROR")


# ------------------------------------------------------------------ 인증 (로그인 필요)
@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("get", "/api/v1/users/me"),
        ("get", "/api/v1/diaries"),
        ("get", "/api/v1/diaries/calendar"),
        ("get", f"/api/v1/diaries/{uuid.uuid4()}"),
        ("delete", f"/api/v1/diaries/{uuid.uuid4()}"),
        ("get", "/api/v1/friends"),
        ("get", "/api/v1/notifications/friend-news"),
    ],
)
def test_private_apis_reject_requests_without_token(anon_client, method, path):
    response = getattr(anon_client, method)(path)
    assert response.status_code == 401
    assert "error" in response.json()


def test_non_bearer_authorization_is_rejected(anon_client):
    response = anon_client.get("/api/v1/users/me", headers={"Authorization": "Basic abc"})
    assert response.status_code == 401


def test_broken_token_is_rejected(anon_client, monkeypatch):
    from backend.app.core import security

    def fake_verify(_token):
        raise security._unauthorized()

    monkeypatch.setattr(security, "verify_token", fake_verify)
    response = anon_client.get("/api/v1/users/me", headers={"Authorization": "Bearer broken.token"})
    assert response.status_code == 401


# ------------------------------------------------------------------ 사용자
def test_read_me_returns_profile_and_providers(client, monkeypatch):
    monkeypatch.setattr(users_api.user_service, "get_or_create_user", lambda db, auth_user: (_user(), False))
    response = client.get("/api/v1/users/me")
    assert response.status_code == 200
    body = response.json()
    assert body["id"] == str(ME_ID)
    assert body["site_name"] == "이류"
    assert body["providers"] == ["naver"]
    assert body["is_new_user"] is False


def test_read_me_marks_first_login_as_new_user(client, monkeypatch):
    new_user = _user(site_name=None, onboarding_completed=False)
    monkeypatch.setattr(users_api.user_service, "get_or_create_user", lambda db, auth_user: (new_user, True))
    body = client.get("/api/v1/users/me").json()
    assert body["is_new_user"] is True
    assert body["site_name"] is None


def test_update_me_rejects_wrong_gender_value(client, monkeypatch):
    monkeypatch.setattr(users_api.user_service, "get_or_create_user", lambda db, auth_user: (_user(), False))
    _assert_error(client.patch("/api/v1/users/me", json={"gender": "unknown"}), 422, "VALIDATION_ERROR")


def test_update_me_passes_taken_site_name_error(client, monkeypatch):
    monkeypatch.setattr(users_api.user_service, "get_or_create_user", lambda db, auth_user: (_user(), False))

    def taken(db, user, body):
        raise AppError("SITE_NAME_TAKEN", "이미 사용 중인 닉네임이에요.", 409)

    monkeypatch.setattr(users_api.user_service, "update_me", taken)
    _assert_error(client.patch("/api/v1/users/me", json={"site_name": "드로리"}), 409, "SITE_NAME_TAKEN")


def test_site_name_check_requires_name_query(client):
    _assert_error(client.get("/api/v1/users/site-name/check"), 422, "VALIDATION_ERROR")


# ------------------------------------------------------------------ 일기: 목록·조회
def test_list_diaries_returns_my_diaries_with_paging(client, monkeypatch):
    captured = {}

    def fake_list(db, user_id, date_from, date_to, page, size):
        captured.update(user_id=user_id, page=page, size=size)
        return [_diary(), _diary(diary_date=date(2026, 12, 21))], 2

    monkeypatch.setattr(diaries_api.diary_service, "list_my_diaries", fake_list)
    response = client.get("/api/v1/diaries", params={"page": 1, "size": 20})
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 2 and len(body["items"]) == 2
    assert captured == {"user_id": ME_ID, "page": 1, "size": 20}  # 로그인한 사람 기준으로만 조회


def test_list_diaries_rejects_too_large_page_size(client):
    _assert_error(client.get("/api/v1/diaries", params={"size": 1000}), 422, "VALIDATION_ERROR")


def test_read_diary_returns_text_diary_with_font(client, db, monkeypatch):
    db.scalar.return_value = None  # AI 분석 결과 없음
    diary = _diary(font_id=3, font_family="Nanum Pen Script")
    monkeypatch.setattr(diaries_api.diary_service, "get_my_diary", lambda db, user_id, diary_id: diary)
    body = client.get(f"/api/v1/diaries/{diary.id}").json()
    assert body["title"] == "첫눈 오던 날"
    assert body["content"] == "퇴근길에 첫눈이 내렸다."  # 원문 그대로
    assert body["font_family"] == "Nanum Pen Script"
    assert body["img_url"] is None and body["image_url"] is None


def test_read_diary_of_someone_else_is_not_found(client, monkeypatch):
    def not_mine(db, user_id, diary_id):
        raise AppError("DIARY_NOT_FOUND", "일기를 찾을 수 없습니다.", 404)

    monkeypatch.setattr(diaries_api.diary_service, "get_my_diary", not_mine)
    _assert_error(client.get(f"/api/v1/diaries/{uuid.uuid4()}"), 404, "DIARY_NOT_FOUND")


def test_read_diary_with_invalid_id_is_validation_error(client):
    _assert_error(client.get("/api/v1/diaries/not-a-uuid"), 422, "VALIDATION_ERROR")


# ------------------------------------------------------------------ 일기: 작성·수정·삭제 입력 검증
@pytest.mark.parametrize(
    "payload",
    [
        {"diary_date": "2026-12-22", "title": "", "content": "본문"},
        {"diary_date": "2026-12-22", "title": "제목", "content": "   "},
        {"diary_date": "2026-12-22", "title": "가" * 31, "content": "본문"},
        {"diary_date": "2026-12-22", "title": "제목", "content": "가" * 1001},
        {"diary_date": "2026-13-40", "title": "제목", "content": "본문"},
        {"title": "제목", "content": "본문"},
    ],
    ids=["빈 제목", "공백 본문", "제목 31자", "본문 1001자", "없는 날짜", "날짜 없음"],
)
def test_create_diary_rejects_invalid_input(client, payload):
    _assert_error(client.post("/api/v1/diaries", json=payload), 422, "VALIDATION_ERROR")


def test_validation_error_does_not_echo_diary_content(client):
    secret = "아무에게도 말 못 한 이야기" * 100
    response = client.post("/api/v1/diaries", json={"diary_date": "2026-12-22", "title": "제목", "content": secret})
    assert response.status_code == 422
    assert "아무에게도" not in response.text  # 일기 본문이 에러 응답에 노출되지 않음


def test_delete_my_diary(client, monkeypatch):
    diary = _diary()
    deleted = []
    monkeypatch.setattr(diaries_api.diary_service, "get_my_diary", lambda db, user_id, diary_id: diary)
    monkeypatch.setattr(diaries_api.diary_service, "delete_diary", lambda db, d: deleted.append(d.id))
    response = client.delete(f"/api/v1/diaries/{diary.id}")
    assert response.status_code == 204
    assert deleted == [diary.id]


def test_delete_someone_elses_diary_is_blocked(client, monkeypatch):
    deleted = []

    def not_mine(db, user_id, diary_id):
        raise AppError("DIARY_NOT_FOUND", "일기를 찾을 수 없습니다.", 404)

    monkeypatch.setattr(diaries_api.diary_service, "get_my_diary", not_mine)
    monkeypatch.setattr(diaries_api.diary_service, "delete_diary", lambda db, d: deleted.append(d))
    _assert_error(client.delete(f"/api/v1/diaries/{uuid.uuid4()}"), 404, "DIARY_NOT_FOUND")
    assert deleted == []  # 지우는 함수까지 가지 않음


def test_emotion_stats_rejects_wrong_month_format(client):
    _assert_error(client.get("/api/v1/diaries/emotion-stats", params={"month": "2026/12"}), 422, "VALIDATION_ERROR")


# ------------------------------------------------------------------ 권한 규칙 (서비스 함수 직접)
def test_get_my_diary_raises_not_found_when_no_row():
    db = MagicMock()
    db.scalar.return_value = None  # 내 일기가 아니면 조건(user_id)에 걸려 행이 없다
    with pytest.raises(AppError) as error:
        diary_service.get_my_diary(db, ME_ID, uuid.uuid4())
    assert error.value.code == "DIARY_NOT_FOUND" and error.value.status_code == 404


def test_cannot_send_friend_request_to_myself(monkeypatch):
    me = _user()
    monkeypatch.setattr(friend_service, "_find_active_user_by_site_name", lambda db, name: me)
    with pytest.raises(AppError) as error:
        friend_service.send_request(MagicMock(), me, "이류")
    assert error.value.code == "CANNOT_FRIEND_SELF"


def test_friend_request_needs_my_site_name_first():
    with pytest.raises(AppError) as error:
        friend_service.send_request(MagicMock(), _user(site_name=None), "드로리")
    assert error.value.code == "SITE_NAME_REQUIRED"


@pytest.mark.parametrize(
    ("status", "requester", "code"),
    [
        ("accepted", ME_ID, "ALREADY_FRIENDS"),
        ("pending", ME_ID, "REQUEST_ALREADY_SENT"),
        ("pending", OTHER_ID, "REQUEST_ALREADY_RECEIVED"),
    ],
)
def test_duplicate_friend_requests_are_blocked(monkeypatch, status, requester, code):
    other = _user(user_id=OTHER_ID, site_name="드로리")
    existing = SimpleNamespace(status=status, requester_id=requester, addressee_id=OTHER_ID if requester == ME_ID else ME_ID)
    monkeypatch.setattr(friend_service, "_find_active_user_by_site_name", lambda db, name: other)
    monkeypatch.setattr(friend_service, "_pair", lambda db, a, b: existing)
    with pytest.raises(AppError) as error:
        friend_service.send_request(MagicMock(), _user(), "드로리")
    assert error.value.code == code
    assert error.value.status_code == 409


def test_friend_diary_requires_friendship(monkeypatch):
    monkeypatch.setattr(friend_service, "_pair", lambda db, a, b: None)
    with pytest.raises(AppError) as error:
        friend_service.get_friend_diary(MagicMock(), _user(), OTHER_ID, uuid.uuid4())
    assert error.value.status_code == 404


def test_friend_diary_api_hides_private_or_non_friend_diary(client, monkeypatch):
    def blocked(db, me, friend_id, diary_id):
        raise AppError("FRIEND_NOT_FOUND", "친구를 찾을 수 없습니다.", 404)

    monkeypatch.setattr(friends_api.friend_service, "get_friend_diary", blocked)
    response = client.get(f"/api/v1/friends/{OTHER_ID}/diaries/{uuid.uuid4()}")
    assert response.status_code == 404


def test_send_friend_request_requires_site_name_field(client):
    _assert_error(client.post("/api/v1/friends/requests", json={}), 422, "VALIDATION_ERROR")
