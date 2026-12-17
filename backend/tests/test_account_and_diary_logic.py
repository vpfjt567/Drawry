"""회원 탈퇴·텍스트 일기·감정 통계 회귀 테스트 (2026-12-16, 신정욱).

실제 DB·Supabase·카카오/구글/네이버를 부르지 않는다. 외부 호출은 모두 가짜(monkeypatch)로 바꾼다.
실행 (루트에서): python -m pytest backend/tests/test_account_and_diary_logic.py -q
"""
import uuid
from datetime import date
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from pydantic import ValidationError

from backend.app.api import diaries as diaries_api
from backend.app.core.errors import AppError
from backend.app.schemas.diaries import DiaryCreate, DiaryUpdate
from backend.app.services import diary_service, user_service
from backend.app.services.emotion_category import EMOTION_CATEGORIES, to_emotion_category


# ------------------------------------------------------------------ 감정 분류 (드로리 표정)
@pytest.mark.parametrize(
    ("emotion", "expected"),
    [
        ("기쁨", "joy"),
        ("슬픔", "sadness"),
        ("분노", "anger"),
        ("두려움", "fear"),
        ("혐오", "disgust"),
        ("불안", "anxiety"),
        ("피로함", "tired"),
        ("지치고 피곤함", "tired"),
        ("설렘", "joy"),
        ("joy", "joy"),
        ("", "calm"),
        (None, "calm"),
        ("알 수 없는 감정", "calm"),
    ],
)
def test_emotion_category_maps_llm_emotion_to_drori_face(emotion, expected):
    assert to_emotion_category(emotion) == expected


# ------------------------------------------------------------------ 이달의 감정 통계
def _fake_db_with_emotions(emotions):
    db = MagicMock()
    db.scalars.return_value.all.return_value = emotions
    return db


def test_emotion_stats_counts_by_category_in_fixed_order():
    db = _fake_db_with_emotions(["기쁨", "설렘", "불안", "슬픔", "기쁨"])
    result = diaries_api.get_emotion_stats(month="2026-12", user=SimpleNamespace(id=uuid.uuid4()), db=db)

    assert result.month == "2026-12"
    assert result.total == 5
    assert result.top_category == "joy"
    # 0개인 감정도 포함해서 항상 같은 순서로 7가지
    assert [item.category for item in result.items] == list(EMOTION_CATEGORIES)
    counts = {item.category: item.count for item in result.items}
    assert counts == {"joy": 3, "sadness": 1, "anger": 0, "fear": 0, "disgust": 0, "anxiety": 1, "tired": 0, "calm": 0}
    assert {item.category: item.label for item in result.items}["anxiety"] == "불안"


def test_emotion_stats_without_diaries_has_no_top_category():
    result = diaries_api.get_emotion_stats(
        month="2026-11", user=SimpleNamespace(id=uuid.uuid4()), db=_fake_db_with_emotions([])
    )
    assert result.total == 0
    assert result.top_category is None
    assert all(item.count == 0 for item in result.items)


def test_emotion_stats_defaults_to_this_month():
    result = diaries_api.get_emotion_stats(
        month=None, user=SimpleNamespace(id=uuid.uuid4()), db=_fake_db_with_emotions([])
    )
    assert result.month == date.today().strftime("%Y-%m")


# ------------------------------------------------------------------ 텍스트 일기 / 그림 삭제 요청 형식
def test_diary_create_allows_text_only_without_image_preview():
    body = DiaryCreate(diary_date=date(2026, 12, 16), title="제목", content="오늘은 글만 쓴다", visibility=False)
    assert body.image_preview_id is None


def test_diary_update_rejects_remove_image_with_new_image_together():
    with pytest.raises(ValidationError):
        DiaryUpdate(remove_image=True, image_preview_id="preview-1")


def test_update_diary_remove_image_clears_img_url_and_keeps_content():
    diary = SimpleNamespace(
        id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        content="원문 그대로",
        visibility=False,
        img_url="diaries/u/d/image.jpg",
        updated_at=None,
    )
    db = MagicMock()
    diary_service.update_diary(db, diary, DiaryUpdate(remove_image=True))

    assert diary.img_url is None
    assert diary.content == "원문 그대로"  # 일기 원문은 건드리지 않는다
    assert not hasattr(diary, "remove_image")  # 요청 필드가 모델에 섞이지 않는다
    db.commit.assert_called_once()


# ------------------------------------------------------------------ 일기 삭제 시 그림 정리
def test_delete_diary_removes_storage_image_after_commit(monkeypatch):
    calls = []
    db = MagicMock()
    db.commit.side_effect = lambda: calls.append("commit")
    monkeypatch.setattr(
        "backend.app.services.storage_service.delete_storage_object", lambda path: calls.append(("delete", path))
    )
    diary_service.delete_diary(db, SimpleNamespace(img_url="diaries/u/d/image.jpg"))
    assert calls == ["commit", ("delete", "diaries/u/d/image.jpg")]


def test_delete_diary_skips_external_image_url(monkeypatch):
    deleted = []
    monkeypatch.setattr("backend.app.services.storage_service.delete_storage_object", deleted.append)
    diary_service.delete_diary(MagicMock(), SimpleNamespace(img_url="https://example.com/mock.png"))
    assert deleted == []


def test_delete_diary_keeps_deletion_even_if_storage_cleanup_fails(monkeypatch):
    def boom(_path):
        raise RuntimeError("storage down")

    monkeypatch.setattr("backend.app.services.storage_service.delete_storage_object", boom)
    db = MagicMock()
    diary_service.delete_diary(db, SimpleNamespace(img_url="diaries/u/d/image.jpg"))  # 예외가 밖으로 나오지 않음
    db.commit.assert_called_once()


# ------------------------------------------------------------------ 탈퇴: 로그인 수단 확인
def test_provider_is_required_when_social_account_is_linked():
    with pytest.raises(AppError) as error:
        user_service.unlink_provider(["kakao"], None, "token")
    assert error.value.code == "PROVIDER_REQUIRED"


def test_provider_must_be_linked_to_account():
    with pytest.raises(AppError) as error:
        user_service.unlink_provider(["kakao"], "google", "token")
    assert error.value.code == "PROVIDER_NOT_LINKED"


@pytest.mark.parametrize("provider", ["kakao", "google", "naver"])
def test_unlink_requires_fresh_token_for_every_provider(provider):
    with pytest.raises(AppError) as error:
        user_service.unlink_provider([provider], provider, None)
    assert error.value.code == f"{provider.upper()}_UNLINK_TOKEN_MISSING"
    assert error.value.status_code == 400


def _response(status_code, json_body=None):
    return SimpleNamespace(status_code=status_code, ok=200 <= status_code < 300, json=lambda: json_body or {})


def test_google_revoke_failure_blocks_withdrawal(monkeypatch):
    monkeypatch.setattr(user_service.requests, "post", lambda *a, **k: _response(400))
    with pytest.raises(AppError) as error:
        user_service.unlink_provider(["google"], "google", "token")
    assert error.value.code == "GOOGLE_REVOKE_FAILED"


def test_naver_unlink_needs_server_keys(monkeypatch):
    monkeypatch.setattr(user_service.settings, "naver_client_id", "")
    monkeypatch.setattr(user_service.settings, "naver_client_secret", "")
    with pytest.raises(AppError) as error:
        user_service.unlink_provider(["naver"], "naver", "token")
    assert error.value.code == "NAVER_UNLINK_NOT_CONFIGURED"


def test_naver_unlink_success(monkeypatch):
    monkeypatch.setattr(user_service.settings, "naver_client_id", "id")
    monkeypatch.setattr(user_service.settings, "naver_client_secret", "secret")
    sent = {}

    def fake_post(url, data=None, **_):
        sent.update(data)
        return _response(200, {"result": "success"})

    monkeypatch.setattr(user_service.requests, "post", fake_post)
    user_service.unlink_provider(["naver"], "naver", "token")
    assert sent["grant_type"] == "delete" and sent["service_provider"] == "NAVER"


# ------------------------------------------------------------------ 탈퇴: 순서 (해제 → 경로 수집 → 계정 삭제 → 그림 삭제)
@pytest.fixture
def account_env(monkeypatch):
    """탈퇴 흐름의 외부 호출을 모두 가짜로 바꾸고 호출 순서를 기록한다."""
    calls = []
    state = {"unlink_error": None, "admin_status": 200}

    def fake_unlink(linked, provider, token):
        calls.append("unlink")
        if state["unlink_error"]:
            raise state["unlink_error"]

    def fake_collect(_db, _user_id):
        calls.append("collect")
        return ["diaries/u/d/image.jpg"]

    def fake_admin_delete(url, **_):
        calls.append("admin_delete")
        return _response(state["admin_status"])

    def fake_delete_images(_user_id, paths):
        calls.append(("delete_images", tuple(paths)))

    monkeypatch.setattr(user_service, "unlink_provider", fake_unlink)
    monkeypatch.setattr(user_service, "_collect_user_image_paths", fake_collect)
    monkeypatch.setattr(user_service.requests, "delete", fake_admin_delete)
    monkeypatch.setattr(user_service, "_delete_user_images", fake_delete_images)
    monkeypatch.setattr(user_service.settings, "supabase_url", "https://example.supabase.co")
    monkeypatch.setattr(user_service.settings, "supabase_service_role_key", "service-key")
    return calls, state


def _delete(provider="kakao"):
    user_service.delete_account(
        MagicMock(), uuid.uuid4(), linked_providers=[provider], login_provider=provider, provider_access_token="t"
    )


def test_withdrawal_runs_in_safe_order(account_env):
    calls, _ = account_env
    _delete()
    assert calls == ["unlink", "collect", "admin_delete", ("delete_images", ("diaries/u/d/image.jpg",))]


def test_unlink_failure_keeps_account_and_images(account_env):
    calls, state = account_env
    state["unlink_error"] = AppError("KAKAO_UNLINK_FAILED", "실패", 502)
    with pytest.raises(AppError):
        _delete()
    assert calls == ["unlink"]  # 계정 삭제·그림 삭제로 넘어가지 않음


def test_account_delete_failure_keeps_images(account_env):
    calls, state = account_env
    state["admin_status"] = 500
    with pytest.raises(AppError) as error:
        _delete()
    assert error.value.code == "ACCOUNT_DELETE_FAILED"
    assert calls == ["unlink", "collect", "admin_delete"]  # 그림은 지우지 않음


def test_already_deleted_account_still_cleans_images(account_env):
    calls, state = account_env
    state["admin_status"] = 404  # 이미 삭제된 계정 → 탈퇴 완료로 보고 그림 정리
    _delete()
    assert calls[-1][0] == "delete_images"


# ------------------------------------------------------------------ 탈퇴: 그림 정리 범위
def test_delete_user_images_includes_unlinked_files_in_user_folders(monkeypatch):
    user_id = uuid.uuid4()
    listed = {
        f"diaries/{user_id}": [f"diaries/{user_id}/d1/a.jpg", f"diaries/{user_id}/old/b.jpg"],
        f"weekly_comics/{user_id}": [f"weekly_comics/{user_id}/2026-12-07/c.jpg"],
    }
    deleted = []
    monkeypatch.setattr("backend.app.services.storage_service.list_storage_files", lambda prefix: listed[prefix])
    monkeypatch.setattr("backend.app.services.storage_service.delete_storage_objects", deleted.extend)

    user_service._delete_user_images(user_id, [f"diaries/{user_id}/d1/a.jpg"])

    assert sorted(deleted) == sorted(
        [f"diaries/{user_id}/d1/a.jpg", f"diaries/{user_id}/old/b.jpg", f"weekly_comics/{user_id}/2026-12-07/c.jpg"]
    )  # DB에 적힌 그림 + 연결이 끊긴 그림, 중복 없이


def test_delete_user_images_still_deletes_db_paths_when_listing_fails(monkeypatch):
    def boom(_prefix):
        raise RuntimeError("list failed")

    deleted = []
    monkeypatch.setattr("backend.app.services.storage_service.list_storage_files", boom)
    monkeypatch.setattr("backend.app.services.storage_service.delete_storage_objects", deleted.extend)
    user_service._delete_user_images(uuid.uuid4(), ["diaries/u/d/image.jpg"])
    assert deleted == ["diaries/u/d/image.jpg"]
