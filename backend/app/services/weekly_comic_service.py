"""주간 만화 조회·생성·권한 처리. 작업 진행 상태는 프로세스 메모리에서만 관리한다."""

import logging
import threading
import time
import uuid
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.database import SessionLocal, engine
from backend.app.core.errors import AppError
from backend.app.models.diary import Diary
from backend.app.models.friendship import Friendship
from backend.app.models.theme import Theme
from backend.app.models.user import User
from backend.app.models.weekly_comic import WeeklyComic, WeeklyComicDiary
from backend.app.services.storage_service import (
    StorageError,
    create_signed_image_url,
    create_signed_image_urls,
    delete_storage_object,
    upload_image_data_uri,
)
from backend.app.services.weekly_comic_analyzer import analyze_weekly_diaries
from backend.app.services.weekly_comic_prompt import build_weekly_comic_prompt

logger = logging.getLogger(__name__)
KST = timezone(timedelta(hours=9))
ORDINALS = ("첫째", "둘째", "셋째", "넷째", "다섯째")

# 작업 상태는 기존 테이블 구조를 바꾸지 않도록 서버 메모리에만 둔다.
# 서버 재시작 시 진행 중 상태는 사라지며, 완성된 만화는 기존 weekly_comics에 남는다.
_JOB_LOCK = threading.RLock()
_JOBS: dict[uuid.UUID, dict] = {}
_WEEK_JOBS: dict[tuple[uuid.UUID, date], uuid.UUID] = {}


def today_kst() -> date:
    return datetime.now(KST).date()


def week_bounds(reference_date: date, today: date | None = None) -> tuple[date, date]:
    today = today or today_kst()
    monday = reference_date - timedelta(days=reference_date.weekday())
    if monday > today:
        raise AppError("WEEKLY_COMIC_FUTURE_WEEK", "미래 주차는 조회하거나 생성할 수 없습니다.", 400)
    return monday, min(monday + timedelta(days=6), today)


def default_week(today: date | None = None) -> tuple[date, date]:
    today = today or today_kst()
    current_monday = today - timedelta(days=today.weekday())
    return week_bounds(current_monday - timedelta(days=7), today)


def _week_title(start_date: date) -> str:
    thursday = start_date + timedelta(days=3)
    ordinal = min(5, (thursday.day - 1) // 7 + 1)
    return f"{thursday.month}월 {ORDINALS[ordinal - 1]} 주 한주만화"


def diary_count(db: Session, user_id: uuid.UUID, start_date: date, end_date: date) -> int:
    return db.scalar(
        select(func.count()).select_from(Diary).where(
            Diary.user_id == user_id,
            Diary.diary_date >= start_date,
            Diary.diary_date <= end_date,
        )
    ) or 0


def _signed_comic(comic: WeeklyComic, image_url: str | None = None) -> dict:
    if image_url is None and comic.img_url:
        try:
            image_url = create_signed_image_url(comic.img_url)
        except StorageError as error:
            logger.warning("주간 만화 서명 URL 발급 실패: %s", type(error).__name__)
    return {
        "id": comic.id,
        "user_id": comic.user_id,
        "title": comic.title,
        "summary": comic.summary,
        "img_url": comic.img_url,
        "image_url": image_url,
        "visibility": comic.visibility,
        "start_date": comic.start_date,
        "end_date": comic.end_date,
    }


def _job_payload(job: dict | None) -> dict | None:
    if job is None:
        return None
    return {
        "job_id": job["job_id"],
        "start_date": job["start_date"],
        "end_date": job["end_date"],
        "status": job["status"],
        "stage": job["stage"],
        "updated_at": job["updated_at"],
    }


def _get_week_job(user_id: uuid.UUID, start_date: date) -> dict | None:
    with _JOB_LOCK:
        job_id = _WEEK_JOBS.get((user_id, start_date))
        job = _JOBS.get(job_id) if job_id else None
        return dict(job) if job else None


def _update_job(job_id: uuid.UUID, **changes) -> dict | None:
    with _JOB_LOCK:
        job = _JOBS.get(job_id)
        if job is None:
            return None
        job.update(changes)
        job["updated_at"] = datetime.now(timezone.utc)
        return dict(job)


def _cleanup_orphan(path: str | None, current_path: str | None = None) -> None:
    if not path or path == current_path or path.startswith(("https://", "http://")):
        return
    try:
        delete_storage_object(path)
    except StorageError as error:
        logger.error("주간 만화 고아 이미지 정리 실패: error=%s", type(error).__name__)


def create_or_resume_job(db: Session, user: User, reference_date: date) -> dict:
    start_date, end_date = week_bounds(reference_date)
    if diary_count(db, user.id, start_date, end_date) == 0:
        raise AppError("WEEKLY_COMIC_NO_DIARIES", "선택한 주차에 일기가 없어 만화를 만들 수 없습니다.", 422)
    if user.theme_id is None:
        raise AppError("WEEKLY_COMIC_THEME_REQUIRED", "마이페이지에서 기본 그림 테마를 먼저 선택해 주세요.", 422)
    theme = db.get(Theme, user.theme_id)
    if theme is None or not (theme.type_style or "").strip():
        raise AppError("WEEKLY_COMIC_THEME_INVALID", "기본 그림 테마 설정을 찾을 수 없습니다.", 422)

    week_key = (user.id, start_date)
    with _JOB_LOCK:
        prior_id = _WEEK_JOBS.get(week_key)
        prior = _JOBS.get(prior_id) if prior_id else None
        if prior and prior["status"] in ("queued", "processing"):
            return dict(prior)
        if prior_id:
            _JOBS.pop(prior_id, None)

        job = {
            "job_id": uuid.uuid4(),
            "user_id": user.id,
            "theme_id": theme.id,
            "start_date": start_date,
            "end_date": end_date,
            "status": "queued",
            "stage": "queued",
            "storage_path": None,
            "updated_at": datetime.now(timezone.utc),
        }
        _JOBS[job["job_id"]] = job
        _WEEK_JOBS[week_key] = job["job_id"]
        return dict(job)


def get_my_job(db: Session, user_id: uuid.UUID, job_id: uuid.UUID) -> dict:
    with _JOB_LOCK:
        job = _JOBS.get(job_id)
        if job is None or job["user_id"] != user_id:
            raise AppError("WEEKLY_COMIC_JOB_NOT_FOUND", "한주만화 작업을 찾을 수 없습니다.", 404)
        return dict(job)


def get_week_status(db: Session, user_id: uuid.UUID, reference_date: date) -> dict:
    start_date, end_date = week_bounds(reference_date)
    comic = db.scalar(
        select(WeeklyComic).where(WeeklyComic.user_id == user_id, WeeklyComic.start_date == start_date)
    )
    job = _get_week_job(user_id, start_date)
    return {
        "start_date": start_date,
        "end_date": end_date,
        "diary_count": diary_count(db, user_id, start_date, end_date),
        "comic": _signed_comic(comic) if comic else None,
        "job": _job_payload(job),
    }


def list_my_comics(db: Session, user_id: uuid.UUID) -> list[dict]:
    comics = db.scalars(
        select(WeeklyComic).where(WeeklyComic.user_id == user_id).order_by(WeeklyComic.start_date.desc())
    ).all()
    try:
        signed = create_signed_image_urls([comic.img_url for comic in comics])
    except StorageError as error:
        logger.warning("주간 만화 목록 서명 URL 발급 실패: %s", type(error).__name__)
        signed = {}
    return [_signed_comic(comic, signed.get(comic.img_url)) for comic in comics]


def get_my_comic(db: Session, user_id: uuid.UUID, comic_id: uuid.UUID) -> WeeklyComic:
    comic = db.scalar(select(WeeklyComic).where(WeeklyComic.id == comic_id, WeeklyComic.user_id == user_id))
    if comic is None:
        raise AppError("WEEKLY_COMIC_NOT_FOUND", "한주만화를 찾을 수 없습니다.", 404)
    return comic


def has_active_job(db: Session, user_id: uuid.UUID, start_date: date) -> bool:
    job = _get_week_job(user_id, start_date)
    return bool(job and job["status"] in ("queued", "processing"))


def get_friend_comics(db: Session, me_id: uuid.UUID, friend_id: uuid.UUID) -> list[dict]:
    is_friend = db.scalar(
        select(Friendship.id).where(
            Friendship.status == "accepted",
            ((Friendship.requester_id == me_id) & (Friendship.addressee_id == friend_id))
            | ((Friendship.requester_id == friend_id) & (Friendship.addressee_id == me_id)),
        )
    )
    if me_id == friend_id or is_friend is None:
        raise AppError("FRIEND_NOT_FOUND", "친구를 찾을 수 없습니다.", 404)
    comics = db.scalars(
        select(WeeklyComic)
        .where(WeeklyComic.user_id == friend_id, WeeklyComic.visibility.is_(True))
        .order_by(WeeklyComic.start_date.desc())
    ).all()
    try:
        signed = create_signed_image_urls([comic.img_url for comic in comics])
    except StorageError as error:
        logger.warning("친구 주간 만화 서명 URL 발급 실패: %s", type(error).__name__)
        signed = {}
    return [_signed_comic(comic, signed.get(comic.img_url)) for comic in comics]


def get_friend_comic(db: Session, me_id: uuid.UUID, friend_id: uuid.UUID, comic_id: uuid.UUID) -> WeeklyComic:
    get_friend_comics(db, me_id, friend_id)
    comic = db.scalar(
        select(WeeklyComic).where(
            WeeklyComic.id == comic_id,
            WeeklyComic.user_id == friend_id,
            WeeklyComic.visibility.is_(True),
        )
    )
    if comic is None:
        raise AppError("WEEKLY_COMIC_NOT_FOUND", "한주만화를 찾을 수 없습니다.", 404)
    return comic


def update_visibility(db: Session, comic: WeeklyComic, visibility: bool) -> WeeklyComic:
    comic.visibility = visibility
    db.commit()
    db.refresh(comic)
    return comic


def delete_comic(db: Session, comic: WeeklyComic) -> None:
    image_path = comic.img_url
    db.delete(comic)
    db.commit()
    _cleanup_orphan(image_path)


def assert_diary_week_unlocked(db: Session, user_id: uuid.UUID, diary_date: date) -> None:
    with _JOB_LOCK:
        locked = any(
            job["user_id"] == user_id
            and job["status"] in ("queued", "processing")
            and job["start_date"] <= diary_date <= job["end_date"]
            for job in _JOBS.values()
        )
    if locked:
        raise AppError(
            "WEEKLY_COMIC_IN_PROGRESS",
            "이 일기가 포함된 한주만화를 만드는 중이라 지금은 수정하거나 삭제할 수 없습니다.",
            409,
        )


def _set_stage(job_id: uuid.UUID, stage: str) -> bool:
    job = _update_job(job_id, stage=stage)
    return bool(job and job["status"] == "processing")


def run_weekly_comic_job(job_id: uuid.UUID) -> None:
    """현재 프로세스에서 실행한다. 작업 상태는 메모리에, 완성 결과는 기존 weekly_comics 테이블에 저장한다."""
    with _JOB_LOCK:
        job = _JOBS.get(job_id)
        if job is None or job["status"] != "queued":
            return
        job["status"] = "processing"
        job["stage"] = "analyzing"
        job["updated_at"] = datetime.now(timezone.utc)
        job = dict(job)

    if engine is None:
        _update_job(job_id, status="failed", stage="failed")
        return

    db = SessionLocal()
    uploaded_path: str | None = None
    try:
        user_id = job["user_id"]
        theme_id = job["theme_id"]
        start_date = job["start_date"]
        end_date = job["end_date"]
        diaries = db.scalars(
            select(Diary)
            .where(
                Diary.user_id == user_id,
                Diary.diary_date >= start_date,
                Diary.diary_date <= end_date,
            )
            .order_by(Diary.diary_date.asc(), Diary.created_at.asc())
        ).all()
        if not diaries:
            raise ValueError("선택한 주차의 일기를 찾을 수 없습니다.")
        theme = db.get(Theme, theme_id)
        if theme is None or not (theme.type_style or "").strip():
            raise ValueError("작업을 시작할 때 선택한 테마를 찾을 수 없습니다.")

        analysis = analyze_weekly_diaries(
            [{"date": diary.diary_date, "title": diary.title, "content": diary.content} for diary in diaries]
        )
        if not _set_stage(job_id, "composing"):
            return
        prompt = build_weekly_comic_prompt(analysis, theme.img_type, theme.type_style)
        if not _set_stage(job_id, "generating"):
            return

        image_data_uri: str | None = None
        image_url: str | None = None
        if settings.use_mock_image:
            time.sleep(max(0.0, settings.mock_delay_seconds) / 2)
            image_url = settings.mock_image_url
        else:
            from backend.app.services.theme_image_generator import generate_image

            image_data_uri = generate_image(prompt)

        if not _set_stage(job_id, "saving"):
            return
        if image_data_uri:
            stored = upload_image_data_uri(
                image_data_uri,
                object_path_prefix=f"weekly_comics/{user_id}/{start_date.isoformat()}",
            )
            uploaded_path = stored.storage_path
            saved_path = stored.storage_path
        else:
            saved_path = image_url
        if not saved_path:
            raise ValueError("생성된 만화 이미지 주소가 비어 있습니다.")

        prior_comic = db.scalar(
            select(WeeklyComic)
            .where(WeeklyComic.user_id == user_id, WeeklyComic.start_date == start_date)
            .with_for_update()
        )
        old_path = prior_comic.img_url if prior_comic else None
        if prior_comic is None:
            comic = WeeklyComic(
                id=uuid.uuid4(),
                user_id=user_id,
                title=_week_title(start_date),
                summary=analysis.summary.strip(),
                img_url=saved_path,
                visibility=False,
                start_date=start_date,
                end_date=end_date,
            )
            db.add(comic)
            db.flush()
        else:
            comic = prior_comic
            comic.title = _week_title(start_date)
            comic.summary = analysis.summary.strip()
            comic.img_url = saved_path
            comic.end_date = end_date

        db.execute(delete(WeeklyComicDiary).where(WeeklyComicDiary.comic_id == comic.id))
        db.add_all([WeeklyComicDiary(comic_id=comic.id, diary_id=diary.id) for diary in diaries])
        db.commit()
        uploaded_path = None
        _update_job(job_id, status="completed", stage="completed", storage_path=saved_path)
        if old_path and old_path != saved_path:
            _cleanup_orphan(old_path, saved_path)
    except Exception as error:
        db.rollback()
        _cleanup_orphan(uploaded_path)
        _update_job(job_id, status="failed", stage="failed")
        logger.error("주간 만화 생성 실패: job_id=%s error=%s", job_id, type(error).__name__)
    finally:
        db.close()
