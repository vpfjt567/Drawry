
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
from backend.app.models.diary_analysis import DiaryAnalysisResult
from backend.app.models.friendship import Friendship
from backend.app.models.theme import Theme
from backend.app.models.user import User
from backend.app.models.weekly_comic import WeeklyComic, WeeklyComicDiary
from backend.app.services.notification_service import COMIC, notify_accepted_friends
from backend.app.services.storage_service import (
    StorageConfigurationError,
    StorageError,
    create_signed_image_url,
    create_signed_image_urls,
    delete_storage_object,
    upload_image_data_uri,
)
from backend.app.services.weekly_comic_image import normalize_weekly_comic_image
from backend.app.services.weekly_comic_analyzer import (
    analyze_weekly_diaries,
    ground_weekly_analysis,
    translate_weekly_sources,
)
from backend.app.schemas.weekly_comics import WeeklyComicAnalysis
from backend.app.services.weekly_comic_prompt import build_weekly_comic_prompt
from backend.app.services.weekly_comic_prompt import validate_weekly_comic_prompt
from backend.app.services.weekly_comic_quality import (
    WeeklyComicQualityError,
    review_weekly_comic_image,
)
from backend.app.services.theme_image_generator import generate_image_with_retries

logger = logging.getLogger(__name__)
KST = timezone(timedelta(hours=9))
ORDINALS = ("첫째", "둘째", "셋째", "넷째", "다섯째")
MAX_QUALITY_GENERATIONS = 3  # 최초 1회 + 품질 실패 재생성 최대 2회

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
            Diary.status == "completed",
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
        "error_message": job.get("error_message"),
        "storage_path": job.get("storage_path"),
        "image_url": job.get("image_url"),
        "generation_attempts": job.get("generation_attempts", 0),
        "api_retries": job.get("api_retries", 0),
        "quality_checked": job.get("quality_checked", False),
        "quality_passed": job.get("quality_passed"),
        "quality_score": job.get("quality_score"),
        "quality_report": job.get("quality_report"),
        "scene_json": job.get("scene_json"),
        "final_prompt": job.get("final_prompt"),
        "final_warning": job.get("final_warning"),
        "image_data_uri": job.get("image_data_uri"),
    }


def _expire_stale_job(job: dict) -> None:
    """멈춘 processing 작업을 실패 처리해 다시 만들 수 있게 한다. 호출자는 _JOB_LOCK을 보유한다."""
    if job.get("status") != "processing":
        return
    stale_minutes = max(1, settings.image_job_stale_minutes)
    updated_at = job.get("updated_at")
    if not isinstance(updated_at, datetime):
        return
    if updated_at.tzinfo is None:
        updated_at = updated_at.replace(tzinfo=timezone.utc)
    if datetime.now(timezone.utc) - updated_at < timedelta(minutes=stale_minutes):
        return
    job.update(
        status="failed",
        stage="failed",
        error_message="작업 응답이 오래 없어 중단된 것으로 처리했어요. 다시 만들기를 눌러 주세요.",
        updated_at=datetime.now(timezone.utc),
    )


def _get_week_job(user_id: uuid.UUID, start_date: date) -> dict | None:
    with _JOB_LOCK:
        job_id = _WEEK_JOBS.get((user_id, start_date))
        job = _JOBS.get(job_id) if job_id else None
        if job:
            _expire_stale_job(job)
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


def analyze_week_for_user(db: Session, user_id: uuid.UUID, reference_date: date) -> dict:
    """선택 주간의 저장된 AI 분석을 바탕으로 사용자 확인용 장면 계획을 만든다."""
    start_date, end_date = week_bounds(reference_date)
    diaries = db.scalars(
        select(Diary)
        .where(Diary.user_id == user_id, Diary.diary_date >= start_date, Diary.diary_date <= end_date)
        .order_by(Diary.diary_date.asc(), Diary.created_at.asc())
    ).all()
    if not diaries:
        raise AppError("WEEKLY_COMIC_NO_DIARIES", "선택한 주차에 일기가 없어 만화를 만들 수 없습니다.", 422)
    analyses = db.scalars(
        select(DiaryAnalysisResult).where(DiaryAnalysisResult.diary_id.in_([diary.id for diary in diaries]))
    ).all()
    analyses_by_diary = {item.diary_id: item for item in analyses}
    diary_inputs = []
    for diary in diaries:
        item = analyses_by_diary.get(diary.id)
        analysis_data = (item.analyzed_data or {}) if item else {}
        diary_inputs.append({
            "date": diary.diary_date,
            "ai_summary": analysis_data.get("ai_summaries") or "",
            "emotion": item.emotion if item else "Not specified",
            "emotion_rate": item.emotion_rate if item else 3,
            "keywords": item.keywords if item else [],
        })
    user = db.get(User, user_id)
    profile = {}
    if user:
        if user.gender in {"male", "female"}:
            profile["gender"] = user.gender
        if user.birth_year:
            profile["age"] = max(0, today_kst().year - user.birth_year)
    diary_ids = [diary.id for diary in diaries]
    # 분석 API 세션을 긴 OpenAI 요청 동안 점유하지 않는다.
    db.close()
    # 일기 요약이 없으면 원문으로 대체하지 않는다. 원문은 이 기능의 입력 범위가 아니다.
    english_diaries, _, _ = translate_weekly_sources(diary_inputs, "", "")
    analysis = analyze_weekly_diaries(english_diaries, profile)
    return {
        "start_date": start_date,
        "end_date": end_date,
        "diary_count": len(diaries),
        "diary_ids": diary_ids,
        "analysis": analysis,
        "source_diaries": [
            {
                "date": row["date"],
                "summary": row["ai_summary"],
                "emotion": row["emotion"],
                "emotion_rate": row["emotion_rate"],
                "keywords": row["keywords"],
            }
            for row in english_diaries
        ],
    }


def create_or_resume_job(
    db: Session,
    user: User,
    reference_date: date,
    theme_id: int,
    visibility: bool,
    analysis: WeeklyComicAnalysis,
    source_diaries: list[dict],
) -> dict:
    start_date, end_date = week_bounds(reference_date)
    diaries = db.scalars(
        select(Diary.id).where(
            Diary.user_id == user.id,
            Diary.diary_date >= start_date,
            Diary.diary_date <= end_date,
        ).order_by(Diary.diary_date.asc())
    ).all()
    if not diaries:
        raise AppError("WEEKLY_COMIC_NO_DIARIES", "선택한 주차에 일기가 없어 만화를 만들 수 없습니다.", 422)
    if any(panel.event_date < start_date or panel.event_date > end_date for panel in analysis.panels):
        raise AppError("WEEKLY_COMIC_SCENE_DATE_INVALID", "장면 날짜가 선택한 주간을 벗어났습니다. 다시 분석해 주세요.", 422)
    theme = db.get(Theme, theme_id)
    if theme is None or not (theme.type_style or "").strip():
        raise AppError("WEEKLY_COMIC_THEME_INVALID", "선택한 그림 테마를 찾을 수 없습니다.", 422)

    week_key = (user.id, start_date)
    with _JOB_LOCK:
        prior_id = _WEEK_JOBS.get(week_key)
        prior = _JOBS.get(prior_id) if prior_id else None
        if prior:
            _expire_stale_job(prior)
        if prior and prior["status"] in ("queued", "processing"):
            return dict(prior)
        if prior_id and prior and (prior.get("saved_comic_id") or prior.get("status") != "completed"):
            _JOBS.pop(prior_id, None)

        job = {
            "job_id": uuid.uuid4(),
            "user_id": user.id,
            "theme_id": theme.id,
            "visibility": visibility,
            "analysis": analysis,
            "source_diaries": source_diaries,
            "diary_ids": diaries,
            "start_date": start_date,
            "end_date": end_date,
            "status": "queued",
            "stage": "queued",
            "storage_path": None,
            "updated_at": datetime.now(timezone.utc),
            "generation_attempts": 0,
            "api_retries": 0,
            "quality_checked": False,
            "quality_passed": None,
            "quality_score": None,
            "quality_report": None,
            "scene_json": None,
            "final_prompt": None,
            "final_warning": None,
            "image_data_uri": None,
            "image_url": None,
            "saved_comic_id": None,
        }
        _JOBS[job["job_id"]] = job
        _WEEK_JOBS[week_key] = job["job_id"]
        return dict(job)


def get_my_job(db: Session, user_id: uuid.UUID, job_id: uuid.UUID) -> dict:
    with _JOB_LOCK:
        job = _JOBS.get(job_id)
        if job is None or job["user_id"] != user_id:
            raise AppError("WEEKLY_COMIC_JOB_NOT_FOUND", "한주만화 작업을 찾을 수 없습니다.", 404)
        _expire_stale_job(job)
        return dict(job)


def cancel_my_job(user_id: uuid.UUID, job_id: uuid.UUID) -> None:
    with _JOB_LOCK:
        job = _JOBS.get(job_id)
        if job is None or job["user_id"] != user_id:
            return
        if job.get("saved_comic_id"):
            raise AppError("WEEKLY_COMIC_ALREADY_SAVED", "저장된 만화 작업은 취소할 수 없습니다.", 409)
        job["status"] = "cancelled"
        job["stage"] = "cancelled"
        job["image_data_uri"] = None
        job["updated_at"] = datetime.now(timezone.utc)
        week_key = (user_id, job["start_date"])
        if _WEEK_JOBS.get(week_key) == job_id:
            _WEEK_JOBS.pop(week_key, None)
        _JOBS.pop(job_id, None)


def get_week_status(db: Session, user_id: uuid.UUID, reference_date: date) -> dict:
    start_date, end_date = week_bounds(reference_date)
    comic = db.scalar(
        select(WeeklyComic).where(WeeklyComic.user_id == user_id, WeeklyComic.start_date == start_date)
    )
    job = _get_week_job(user_id, start_date)
    job_payload = _job_payload(job)
    if job_payload:
        # The status widget does not need the large, in-memory preview payload.
        job_payload["image_data_uri"] = None
    return {
        "start_date": start_date,
        "end_date": end_date,
        "diary_count": diary_count(db, user_id, start_date, end_date),
        "comic": _signed_comic(comic) if comic else None,
        "job": job_payload,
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


def _quality_corrections(review) -> list[str]:
    corrections = []
    if not review.ratio_10_7:
        corrections.append("Keep the complete page within an exact landscape 10:7 frame")
    if not review.exactly_four_panels or not review.layout_2x2:
        corrections.append("Render exactly four clearly separated panels in the required 2x2 order")
    if not review.equal_panel_sizes or not review.clear_panel_borders:
        corrections.append("Make all four panels equal and strengthen their borders and gutters")
    if not review.theme_consistent:
        corrections.append("Unify visibly mixed illustration styles while allowing small panel-level variation")
    if not review.protagonist_consistent:
        corrections.append("Restore the identity of documented recurring people; do not guess unspecified appearance")
    if not review.emotion_and_keywords_match:
        corrections.append("Restore the diary's overall emotional direction without changing the core event")
    if review.visible_text_or_dates:
        corrections.append("Remove all visible lettering, dates, numbers, captions, and labels")
    if review.speech_bubbles:
        corrections.append("Remove all speech bubbles and dialogue")
    if review.unsupported_elements:
        corrections.append("Restore the documented core event and remove only story-changing additions")
    if review.score < 70 and not corrections:
        corrections.append("Improve visual clarity and balance without changing any scene data")
    return corrections


def _generate_image_after_preflight(prompt: str):
    """프롬프트 검증에 통과한 경우에만 유료 이미지 API를 호출한다."""
    prompt_length = validate_weekly_comic_prompt(prompt)
    logger.info(
        "weekly_comic_prompt_length=%s weekly_comic_prompt_limit=%s weekly_comic_prompt_valid=True",
        prompt_length,
        2048,
    )
    return generate_image_with_retries(prompt)


def run_weekly_comic_job(job_id: uuid.UUID) -> None:
    """이미 승인된 장면 계획으로 이미지만 생성한다. 저장 버튼 전에는 DB/Storage에 쓰지 않는다."""
    with _JOB_LOCK:
        job = _JOBS.get(job_id)
        if job is None or job["status"] != "queued":
            return
        job["status"] = "processing"
        job["stage"] = "analyzing"
        job["updated_at"] = datetime.now(timezone.utc)
        job = dict(job)

    if engine is None:
        _update_job(
            job_id,
            status="failed",
            stage="failed",
            error_message="데이터베이스 연결을 사용할 수 없어 선택한 테마를 확인하지 못했어요.",
        )
        return

    db: Session | None = SessionLocal()
    try:
        user_id = job["user_id"]
        theme_id = job["theme_id"]
        start_date = job["start_date"]
        end_date = job["end_date"]

        diaries = db.scalars(
            select(Diary)
            .where(
                Diary.user_id == user_id,
                Diary.status == "completed",
                Diary.diary_date >= start_date,
                Diary.diary_date <= end_date,
            )
            .order_by(Diary.diary_date.asc(), Diary.created_at.asc())
        ).all()
        if not diaries:
            raise ValueError("선택한 주차의 일기를 찾을 수 없습니다.")

        db_user = db.get(User, user_id)
        user_gender = db_user.gender if db_user and db_user.gender in {"male", "female"} else None

        analyses = db.scalars(
            select(DiaryAnalysisResult).where(
                DiaryAnalysisResult.diary_id.in_([diary.id for diary in diaries])
            )
        ).all()
        analyses_by_diary = {analysis.diary_id: analysis for analysis in analyses}

        db_diary_sources = []
        for diary in diaries:
            diary_analysis = analyses_by_diary.get(diary.id)
            analyzed_data = (diary_analysis.analyzed_data or {}) if diary_analysis else {}
            ai_summary = analyzed_data.get("ai_summaries")
            if not isinstance(ai_summary, str) or not ai_summary.strip():
                raise ValueError(
                    f"{diary.diary_date.isoformat()} 일기의 AI 요약이 없어 이미지 생성 전에 중단했습니다."
                )
            db_diary_sources.append({
                "date": diary.diary_date,
                "ai_summary": ai_summary,
                "emotion": diary_analysis.emotion if diary_analysis else "Not specified",
                "emotion_rate": diary_analysis.emotion_rate if diary_analysis else 3,
                "keywords": diary_analysis.keywords if diary_analysis else [],
            })

        theme = db.get(Theme, theme_id)
        if theme is None or not (theme.type_style or "").strip():
            raise ValueError("생성 화면에서 선택한 테마를 찾을 수 없습니다.")

        analysis = WeeklyComicAnalysis.model_validate(job["analysis"])

        # LLM/Flux/비전 요청 동안 DB 세션을 점유하지 않는다.
        db.close()
        db = None

        canonical_sources, english_theme_name, english_theme_style = translate_weekly_sources(
            db_diary_sources, theme.img_type or "", theme.type_style or "",
        )
        analysis = ground_weekly_analysis(
            analysis,
            canonical_sources,
            user_gender=user_gender,
        )
        job["source_diaries"] = canonical_sources
        _update_job(
            job_id,
            analysis=analysis,
            source_diaries=canonical_sources,
            scene_json=analysis.model_dump(mode="json"),
        )

        if not _set_stage(job_id, "composing"):
            return

        image_data_uri: str | None = None
        image_url: str | None = None
        final_prompt = ""
        quality_report = None
        quality_checked = False
        quality_passed = None
        quality_score = None
        generation_attempts = 0
        api_retries = 0
        final_warning = None

        _update_job(job_id, scene_json=analysis.model_dump(mode="json"))

        if settings.use_mock_image:
            final_prompt = build_weekly_comic_prompt(
                analysis, english_theme_name, english_theme_style
            )
            prompt_length = validate_weekly_comic_prompt(final_prompt)
            logger.info(
                "weekly_comic_prompt_length=%s weekly_comic_prompt_limit=%s weekly_comic_prompt_valid=True",
                prompt_length,
                2048,
            )
            _update_job(
                job_id,
                generation_attempts=0,
                quality_checked=False,
                quality_passed=None,
                quality_score=None,
                quality_report={
                    "status": "skipped_mock",
                    "reason": "목업 이미지이므로 비전 품질 검증을 건너뛰었습니다.",
                },
                final_prompt=final_prompt,
                final_warning="목업 이미지여서 실제 이미지 품질 검증은 수행되지 않았습니다.",
            )
            time.sleep(max(0.0, settings.mock_delay_seconds) / 2)
            image_url = settings.mock_image_url

        else:
            corrections: list[str] = []

            for attempt in range(1, MAX_QUALITY_GENERATIONS + 1):
                final_prompt = build_weekly_comic_prompt(
                    analysis,
                    english_theme_name,
                    english_theme_style,
                    quality_corrections=corrections,
                )
                if not _set_stage(job_id, "generating"):
                    return

                generated = _generate_image_after_preflight(final_prompt)
                api_retries += generated.api_retries
                generation_attempts = attempt
                image_data_uri = normalize_weekly_comic_image(
                    generated.image_data_uri
                )

                _update_job(
                    job_id,
                    generation_attempts=generation_attempts,
                    api_retries=api_retries,
                    final_prompt=final_prompt,
                    scene_json=analysis.model_dump(mode="json"),
                )

                if not _set_stage(job_id, "validating"):
                    return

                try:
                    review = review_weekly_comic_image(
                        image_data_uri,
                        analysis,
                        final_prompt,
                        diary_summaries=job.get("source_diaries", []),
                    )

                except WeeklyComicQualityError as error:
                    quality_report = {
                        "status": "unavailable",
                        "reason": str(error),
                    }
                    final_warning = "그림은 생성됐지만 자동 품질 확인에 실패했습니다. 미리보기에서 확인해 주세요."
                    logger.warning(
                        "주간 만화 품질 확인 생략: job_id=%s error=%s",
                        job_id,
                        str(error),
                    )
                    break

                quality_checked = True
                quality_passed = review.passed
                quality_score = review.score
                quality_report = review.model_dump(mode="json")
                quality_report["passed"] = quality_passed

                _update_job(
                    job_id,
                    generation_attempts=generation_attempts,
                    api_retries=api_retries,
                    quality_checked=True,
                    quality_passed=quality_passed,
                    quality_score=quality_score,
                    quality_report=quality_report,
                    final_prompt=final_prompt,
                )

                if quality_passed:
                    break

                corrections = _quality_corrections(review)

                if attempt < MAX_QUALITY_GENERATIONS:
                    if not _set_stage(job_id, "retrying"):
                        return
                else:
                    raise ValueError(
                        "최대 3회 생성 후에도 4컷 구성·감정·문자 금지·일기 내용 검증을 통과하지 못해 저장하지 않았습니다."
                    )

            if image_data_uri is None:
                raise ValueError("검증할 생성 이미지가 없습니다.")

        if not image_data_uri and not image_url:
            raise ValueError("생성된 만화 이미지가 비어 있습니다.")

        if not _set_stage(job_id, "completed"):
            return

        _update_job(
            job_id,
            status="completed",
            stage="completed",
            storage_path=None,
            image_url=image_url,
            image_data_uri=image_data_uri,
            generation_attempts=generation_attempts,
            api_retries=api_retries,
            quality_checked=quality_checked,
            quality_passed=quality_passed,
            quality_score=quality_score,
            quality_report=quality_report,
            scene_json=analysis.model_dump(mode="json"),
            final_prompt=final_prompt,
            final_warning=final_warning,
            error_message=None,
        )

    except Exception as error:
        if db is not None:
            db.rollback()

        safe_message = "만화 생성 중 오류가 발생했어요. 설정과 연결 상태를 확인한 뒤 다시 시도해 주세요."

        if isinstance(error, (StorageError,)):
            safe_message = str(error)

        else:
            from backend.app.services.theme_image_generator import ThemeGenerationError
            from backend.app.services.weekly_comic_analyzer import WeeklyComicAnalysisError

            if isinstance(error, ThemeGenerationError):
                with _JOB_LOCK:
                    prior_retries = _JOBS.get(job_id, {}).get("api_retries", 0)
                _update_job(
                    job_id,
                    api_retries=prior_retries + error.api_retries,
                )

            if isinstance(error, (ThemeGenerationError, WeeklyComicAnalysisError)):
                safe_message = str(error)

            elif isinstance(error, ValueError) and "프롬프트" in str(error):
                safe_message = "이미지 생성 프롬프트가 모델 제한을 넘었습니다. 테마나 장면 길이를 확인한 뒤 다시 시도해 주세요."

            elif isinstance(error, ValueError) and "테마" in str(error):
                safe_message = "선택한 테마 정보를 불러오지 못했어요. 테마를 다시 선택해 주세요."

        _update_job(
            job_id,
            status="failed",
            stage="failed",
            error_message=safe_message,
        )

        # 실제 저장된 품질 검사 결과를 가져와 로그에 출력한다.
        with _JOB_LOCK:
            failed_job = dict(_JOBS.get(job_id, {}))

        logger.error(
            "주간 만화 최종 품질 검사 결과: job_id=%s quality_report=%s",
            job_id,
            failed_job.get("quality_report"),
        )

        # 실제 오류 종류, 메시지, 발생 위치와 전체 traceback 출력
        logger.exception(
            "주간 만화 생성 실패: job_id=%s error_type=%s error=%s",
            job_id,
            type(error).__name__,
            error,
        )

    finally:
        if db is not None:
            db.close()


def save_completed_job(db: Session, user_id: uuid.UUID, job_id: uuid.UUID) -> dict:
    """사용자가 저장을 눌렀을 때만 Storage 업로드와 기존 DB 저장을 수행한다."""
    job = get_my_job(db, user_id, job_id)
    if job.get("saved_comic_id"):
        return _signed_comic(get_my_comic(db, user_id, job["saved_comic_id"]))
    if job.get("status") != "completed":
        raise AppError("WEEKLY_COMIC_NOT_READY", "만화 생성이 끝난 뒤 저장할 수 있습니다.", 409)

    image_data_uri = job.get("image_data_uri")
    image_url = job.get("image_url")
    if not image_data_uri and not image_url:
        raise AppError("WEEKLY_COMIC_IMAGE_MISSING", "저장할 미리보기 이미지가 없습니다. 다시 생성해 주세요.", 409)

    user_id = job["user_id"]
    start_date = job["start_date"]
    uploaded_path: str | None = None
    saved_path = image_url
    if image_data_uri:
        try:
            stored = upload_image_data_uri(
                image_data_uri,
                object_path_prefix=f"weekly_comics/{user_id}/{start_date.isoformat()}",
            )
        except StorageConfigurationError as error:
            raise AppError("WEEKLY_COMIC_STORAGE_CONFIG", str(error), 503) from error
        except StorageError as error:
            raise AppError("WEEKLY_COMIC_STORAGE_UPLOAD", str(error), 502) from error
        uploaded_path = stored.storage_path
        saved_path = stored.storage_path

    try:
        prior_comic = db.scalar(
            select(WeeklyComic)
            .where(WeeklyComic.user_id == user_id, WeeklyComic.start_date == start_date)
            .with_for_update()
        )
        old_path = prior_comic.img_url if prior_comic else None
        was_public = bool(prior_comic and prior_comic.visibility)
        analysis = WeeklyComicAnalysis.model_validate(job["analysis"])
        if prior_comic is None:
            comic = WeeklyComic(
                id=uuid.uuid4(),
                user_id=user_id,
                title=_week_title(start_date),
                summary=analysis.summary.strip(),
                img_url=saved_path,
                visibility=bool(job.get("visibility", True)),
                start_date=start_date,
                end_date=job["end_date"],
            )
            db.add(comic)
            db.flush()
        else:
            comic = prior_comic
            comic.title = _week_title(start_date)
            comic.summary = analysis.summary.strip()
            comic.img_url = saved_path
            comic.visibility = bool(job.get("visibility", comic.visibility))
            comic.end_date = job["end_date"]

        db.execute(delete(WeeklyComicDiary).where(WeeklyComicDiary.comic_id == comic.id))
        diary_ids = job.get("diary_ids", [])
        db.add_all([WeeklyComicDiary(comic_id=comic.id, diary_id=diary_id) for diary_id in diary_ids])
        if comic.visibility and not was_public:
            notify_accepted_friends(db, user_id, COMIC, comic.id)
        db.commit()
        db.refresh(comic)
    except Exception:
        db.rollback()
        _cleanup_orphan(uploaded_path)
        raise

    result = _signed_comic(comic)
    with _JOB_LOCK:
        stored_job = _JOBS.get(job_id)
        if stored_job is not None:
            stored_job["saved_comic_id"] = comic.id
            stored_job["storage_path"] = comic.img_url
            stored_job["image_url"] = result.get("image_url")
            stored_job["image_data_uri"] = None
            stored_job["analysis"] = None
            stored_job["scene_json"] = None
            stored_job["source_diaries"] = []
            stored_job["diary_ids"] = []
            stored_job["final_prompt"] = None
            stored_job["stage"] = "saved"
            stored_job["updated_at"] = datetime.now(timezone.utc)
    if old_path and old_path != saved_path:
        _cleanup_orphan(old_path, saved_path)
    return result
