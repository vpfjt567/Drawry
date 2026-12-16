"""Supabase Storage에 남은 '주인 없는' 그림 파일을 찾아 지운다.

대상 (diary_image 버킷의 diaries/<사용자id>/, weekly_comics/<사용자id>/ 폴더만 본다. theme-test 등 다른 폴더는 건드리지 않음)
  1) 탈퇴한 사용자 폴더: 폴더 이름(사용자 id)이 users 테이블에 없는 경우 → 폴더 안 파일 전부
  2) 연결이 끊긴 그림: 사용자는 있지만 어느 일기·한주 만화에도 연결되지 않은 파일
     (일기 삭제 시 그림을 지우지 않던 예전 코드, 다시 생성하기 전 그림 등)
     → 지금 생성·저장 중인 그림을 지우지 않도록 최근 1시간 안에 올라온 파일은 제외

일기 본문·사용자 정보는 출력하지 않는다 (개수와 폴더 id 앞 8자리만).

실행 (루트에서):
  python scripts/cleanup_orphan_images.py                             # 미리보기: 1)·2) 개수만 출력, 아무것도 지우지 않음
  python scripts/cleanup_orphan_images.py --apply                     # 1) 탈퇴한 사용자 폴더의 파일만 삭제
  python scripts/cleanup_orphan_images.py --apply --include-unlinked  # 1) + 2) 연결이 끊긴 파일까지 삭제
  (삭제는 되돌릴 수 없음)
"""
import argparse
import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import text  # noqa: E402

from backend.app.core.database import SessionLocal, engine  # noqa: E402
from backend.app.services.storage_service import (  # noqa: E402
    _request_error,
    _storage_settings,
    delete_storage_objects,
    list_storage_files,
)

ROOT_FOLDERS = ("diaries", "weekly_comics")
RECENT_MARGIN = timedelta(hours=1)


def _list_folder_items(folder: str) -> list[dict]:
    """폴더 바로 아래 항목 (파일·폴더) 목록 그대로. 최근 파일 제외에 필요한 시각 정보까지 받는다."""
    import requests
    from urllib.parse import quote

    supabase_url, service_key, bucket = _storage_settings()
    endpoint = f"{supabase_url}/storage/v1/object/list/{quote(bucket, safe='')}"
    headers = {"apikey": service_key, "Authorization": f"Bearer {service_key}"}
    items, offset = [], 0
    while True:
        response = requests.post(
            endpoint, headers=headers, json={"prefix": folder, "limit": 1000, "offset": offset}, timeout=20
        )
        if not response.ok:
            raise _request_error(response, "이미지 목록 조회")
        page = response.json()
        items.extend(page)
        if len(page) < 1000:
            return items
        offset += 1000


def _is_recent(created_at: str | None, now: datetime) -> bool:
    if not created_at:
        return True  # 시각을 모르면 안전하게 남긴다
    try:
        created = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
    except ValueError:
        return True
    return now - created < RECENT_MARGIN


def _walk_files(folder: str, now: datetime, depth: int = 1) -> list[tuple[str, bool]]:
    """(경로, 최근 파일인지) 목록. 하위 폴더는 3단계까지."""
    result = []
    for item in _list_folder_items(folder):
        path = f"{folder}/{item['name']}"
        if item.get("id"):
            result.append((path, _is_recent(item.get("created_at"), now)))
        elif depth < 3:
            result.extend(_walk_files(path, now, depth + 1))
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="실제로 삭제한다 (기본: 탈퇴한 사용자 폴더만, 되돌릴 수 없음)")
    parser.add_argument(
        "--include-unlinked",
        action="store_true",
        help="--apply 때 2) 일기·만화에 연결되지 않은 파일(현재 사용자 것)까지 삭제한다",
    )
    args = parser.parse_args()

    if engine is None:
        print("DATABASE_URL이 비어 있습니다. 루트 .env를 확인하세요.")
        return

    db = SessionLocal()
    try:
        user_ids = {str(row[0]) for row in db.execute(text("SELECT id FROM public.users"))}
        referenced = {
            row[0]
            for row in db.execute(
                text(
                    "SELECT img_url FROM public.diaries WHERE img_url IS NOT NULL "
                    "UNION SELECT img_url FROM public.weekly_comics WHERE img_url IS NOT NULL"
                )
            )
        }
    finally:
        db.close()

    now = datetime.now(timezone.utc)
    deleted_user_files: list[str] = []
    unlinked_files: list[str] = []
    skipped_recent = 0
    deleted_user_folders: list[str] = []

    for root in ROOT_FOLDERS:
        for item in _list_folder_items(root):
            name = item["name"]
            if item.get("id"):
                continue  # 사용자 폴더가 아닌 파일은 건너뜀
            try:
                uuid.UUID(name)
            except ValueError:
                continue  # 사용자 id 모양이 아닌 폴더는 건드리지 않음
            folder = f"{root}/{name}"
            if name not in user_ids:
                files = list_storage_files(folder)
                if files:
                    deleted_user_folders.append(f"{root}/{name[:8]}… ({len(files)}개)")
                    deleted_user_files.extend(files)
                continue
            for path, recent in _walk_files(folder, now):
                if path in referenced:
                    continue
                if recent:
                    skipped_recent += 1
                    continue
                unlinked_files.append(path)

    print(f"1) 탈퇴한 사용자 폴더의 파일: {len(deleted_user_files)}개")
    for line in deleted_user_folders:
        print(f"   - {line}")
    print(f"2) 일기·만화에 연결되지 않은 파일: {len(unlinked_files)}개")
    print(f"   (최근 1시간 안에 올라와서 남겨 둔 파일: {skipped_recent}개)")

    if not args.apply:
        print("\n미리보기만 했어요.")
        print("  - 1)만 지우기:        --apply")
        print("  - 1) + 2) 지우기:     --apply --include-unlinked")
        return

    targets = deleted_user_files + (unlinked_files if args.include_unlinked else [])
    if not targets:
        print("\n지울 파일이 없어요.")
        return

    delete_storage_objects(targets)
    print(f"\n{len(targets)}개 파일을 삭제했어요.")


if __name__ == "__main__":
    main()
