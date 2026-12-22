
"""주간 만화 조회·생성·권한 처리. 작업 진행 상태는 프로세스 메모리에서만 관리한다."""

import logging
import hashlib
import json
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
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
from backend.app.services.weekly_comic_image import (
    WeeklyComicImageError, compose_square_comic, normalize_weekly_comic_image, square_panel_bytes,
)
from backend.app.services.weekly_comic_analyzer import (
    WeeklyComicAnalysisError,
    analyze_weekly_diaries,
    generate_weekly_story_summary,
    is_weekly_story_summary,
    select_weekly_diaries_by_emotion_rate,
)
from backend.app.schemas.weekly_comics import WeeklyComicAnalysis
from backend.app.services.weekly_comic_prompt import (
    append_weekly_panel_visual_correction,
    build_weekly_panel_prompt,
    validate_weekly_comic_prompt,
)
from backend.app.services.image_theme import MAX_IMAGE_PROMPT_LENGTH
from backend.app.services.weekly_comic_quality import (
    WeeklyComicQualityError,
    review_weekly_comic_panel,
    verify_weekly_panel_prompts,
)
from backend.app.services.theme_image_generator import (
    IMAGE_FAILURE_MESSAGES, ThemeGenerationError, generate_image_with_retries, image_failure_message,
)
from backend.app.services.user_cloudflare_credentials import get_credentials as get_cloudflare_credentials

logger = logging.getLogger(__name__)
KST = timezone(timedelta(hours=9))
ORDINALS = ("첫째", "둘째", "셋째", "넷째", "다섯째")
MAX_PARALLEL_PANEL_GENERATIONS = 4
MIN_WEEKLY_COMIC_DIARIES = 2
MIN_DIARIES_MESSAGE = "한주만화는 일기를 2개 이상 작성해야 만들 수 있어요!"


def _require_minimum_diaries(count: int) -> None:
    if count < MIN_WEEKLY_COMIC_DIARIES:
        raise AppError("WEEKLY_COMIC_NOT_ENOUGH_DIARIES", MIN_DIARIES_MESSAGE, 422)


def _require_analyzable_diaries(count: int) -> None:
    if count < MIN_WEEKLY_COMIC_DIARIES:
        raise AppError("WEEKLY_COMIC_ANALYSIS_NOT_READY", "일기 분석이 아직 준비되지 않았어요. 잠시 후 다시 시도해 주세요.", 422)


def _panel_failure_message(panels: list[dict]) -> str:
    messages = {panel.get("error_message") for panel in panels if panel.get("status") == "failed"}
    for message in IMAGE_FAILURE_MESSAGES.values():
        if message in messages:
            return message
    return IMAGE_FAILURE_MESSAGES["unknown"]


def _image_credentials(db: Session, user_id: uuid.UUID) -> tuple[str, str]:
    try:
        return get_cloudflare_credentials(db, user_id)
    except AppError as error:
        raise AppError("IMAGE_NOT_CONNECTED", IMAGE_FAILURE_MESSAGES["not_connected"], 422) from error

# 작업 상태는 기존 테이블 구조를 바꾸지 않도록 서버 메모리에만 둔다.
# 서버 재시작 시 진행 중 상태는 사라지며, 완성된 만화는 기존 weekly_comics에 남는다.
_JOB_LOCK = threading.RLock()
_JOBS: dict[uuid.UUID, dict] = {}
_WEEK_JOBS: dict[tuple[uuid.UUID, date], uuid.UUID] = {}
_PANEL_EXECUTOR = ThreadPoolExecutor(
    max_workers=MAX_PARALLEL_PANEL_GENERATIONS,
    thread_name_prefix="weekly-comic-panel",
)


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


_EMPTY_AI_SUMMARY_VALUES = {"-", "n/a", "na", "none", "null", "undefined", "요약 없음", "해당 없음", "정보 없음"}


def _usable_ai_summary(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    summary = value.strip()
    if not summary or summary.casefold() in _EMPTY_AI_SUMMARY_VALUES:
        return None
    return summary


def _read_ai_summary(analyzed_data: object, diary_id: uuid.UUID, job_id: uuid.UUID | None = None) -> str | None:
    timestamp = datetime.now(timezone.utc).isoformat()
    if not isinstance(analyzed_data, dict):
        logger.error(
            "timestamp=%s stage=analysis_json_parse job_id=%s diary_id=%s error_type=InvalidAnalyzedData file=weekly_comic_service.py function=_read_ai_summary message=analyzed_data must be a JSON object (type=%s)",
            timestamp, job_id or "analysis-preview", diary_id, type(analyzed_data).__name__,
        )
        return None
    value = analyzed_data.get("ai_summaries")
    summary = _usable_ai_summary(value)
    if summary is None:
        logger.warning(
            "timestamp=%s stage=summary_read job_id=%s diary_id=%s error_type=SummaryMissingOrInvalid file=weekly_comic_service.py function=_read_ai_summary message=ai_summaries is missing, empty, or not a string (type=%s)",
            timestamp, job_id or "analysis-preview", diary_id, type(value).__name__,
        )
    return summary


def _weekly_source_signature(
    sources: list[dict], profile: dict, theme_style: str, diary_ids: list[uuid.UUID] | None = None,
) -> str:
    material = json.dumps(
        {"sources": sources, "diary_ids": diary_ids or [], "profile": profile, "theme_style": theme_style},
        ensure_ascii=False, sort_keys=True, default=str,
    )
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def _signed_comic(
    comic: WeeklyComic,
    image_url: str | None = None,
    summary_override: str | None = None,
) -> dict:
    if image_url is None and comic.img_url:
        try:
            image_url = create_signed_image_url(comic.img_url)
        except StorageError as error:
            logger.warning("주간 만화 서명 URL 발급 실패: %s", type(error).__name__)
    return {
        "id": comic.id,
        "user_id": comic.user_id,
        "title": comic.title,
        "summary": summary_override if summary_override is not None else comic.summary,
        "img_url": comic.img_url,
        "image_url": image_url,
        "visibility": comic.visibility,
        "start_date": comic.start_date,
        "end_date": comic.end_date,
    }


def _story_overrides_for_comics(db: Session, comics: list[WeeklyComic]) -> dict[uuid.UUID, str]:
    """Build display-only Korean stories for legacy rows whose summary contains image instructions."""
    invalid = [comic for comic in comics if not is_weekly_story_summary(comic.summary)]
    if not invalid:
        return {}

    comic_ids = [comic.id for comic in invalid]
    rows = db.execute(
        select(
            WeeklyComicDiary.comic_id,
            Diary.diary_date,
            DiaryAnalysisResult.diary_id,
            DiaryAnalysisResult.analyzed_data,
        )
        .join(Diary, Diary.id == WeeklyComicDiary.diary_id)
        .join(DiaryAnalysisResult, DiaryAnalysisResult.diary_id == Diary.id)
        .where(WeeklyComicDiary.comic_id.in_(comic_ids))
        .order_by(WeeklyComicDiary.comic_id, Diary.diary_date.asc(), Diary.created_at.asc())
    ).all()
    entries_by_comic: dict[uuid.UUID, list[dict]] = {comic_id: [] for comic_id in comic_ids}
    for comic_id, diary_date, diary_id, analyzed_data in rows:
        summary = analyzed_data.get("ai_summaries") if isinstance(analyzed_data, dict) else None
        summary = _usable_ai_summary(summary)
        if summary:
            entries_by_comic[comic_id].append({
                "date": diary_date,
                "diary_id": diary_id,
                "ai_summary": summary,
            })

    return {
        comic_id: generate_weekly_story_summary(entries) if entries else "이번 주 일기 내용을 불러오지 못했어요."
        for comic_id, entries in entries_by_comic.items()
    }


def signed_comic_for_display(db: Session, comic: WeeklyComic, image_url: str | None = None) -> dict:
    """Return the unchanged API shape, correcting legacy prompt-like summaries only in the response."""
    override = _story_overrides_for_comics(db, [comic]).get(comic.id)
    return _signed_comic(comic, image_url, override)


def _log_panel_preflight_errors(job_id: uuid.UUID, errors: dict[int, str]) -> None:
    """Log deterministic preflight rejections that do not raise exceptions."""
    for panel_number, message in sorted(errors.items()):
        logger.error(
            "timestamp=%s stage=prompt_preflight job_id=%s panel=%s status=REJECTED image_api_requested=False error_type=PromptFactCheckFailed file=weekly_comic_service.py function=_build_fact_checked_panel_prompts reason=%s",
            datetime.now(timezone.utc).isoformat(), job_id, panel_number, message,
        )


def _weekly_sources_by_date(sources: list[dict]) -> dict[str, dict]:
    by_date = {}
    for source in sources:
        entries = source.get("diary_summaries") or [source]
        for entry in entries:
            raw_date = entry.get("date") or source.get("date")
            if raw_date is None:
                continue
            key = raw_date.isoformat() if hasattr(raw_date, "isoformat") else str(raw_date)
            by_date[key] = {
                **entry,
                "diary_id": entry.get("diary_id") or source.get("diary_id"),
                "ai_summary": entry.get("summary") or entry.get("ai_summary") or "",
                "diary_text": entry.get("diary_text") or source.get("diary_text") or "",
            }
    return by_date


def _panel_review_defect_score(review, expected_gender: str | None) -> int:
    """Prioritize preserving the diary's core event over cosmetic defects."""
    return (
        100 * (not review.core_event_matches)
        + 50 * review.unsupported_major_event
        + 20 * bool(expected_gender and not review.gender_matches)
        + 10 * review.text_or_bubbles_present
        + 5 * review.person_body_cropped
    )


def _panel_review_needs_retry(review, expected_gender: str | None) -> bool:
    return bool(
        not review.core_event_matches
        or review.unsupported_major_event
        or (expected_gender and not review.gender_matches)
        or review.text_or_bubbles_present
        or review.person_body_cropped
    )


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
        "panel_results": [
            {key: panel.get(key) for key in ("panel_number", "status", "retry_count", "error_message", "quality_report")}
            for panel in job.get("panel_results", [])
        ],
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
    for attempt in range(3):
        try:
            delete_storage_object(path)
            return
        except StorageError as error:
            if attempt == 2:
                logger.error("주간 만화 고아 이미지 정리 실패: error=%s", type(error).__name__)
            else:
                time.sleep(0.25 * (attempt + 1))


def analyze_week_for_user(db: Session, user_id: uuid.UUID, reference_date: date) -> dict:
    """선택 주간의 저장된 AI 분석을 바탕으로 사용자 확인용 장면 계획을 만든다."""
    start_date, end_date = week_bounds(reference_date)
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
    _require_minimum_diaries(len(diaries))
    analyses = db.scalars(
        select(DiaryAnalysisResult).where(DiaryAnalysisResult.diary_id.in_([diary.id for diary in diaries]))
    ).all()
    analyses_by_diary = {item.diary_id: item for item in analyses}
    diary_inputs = []
    valid_diary_ids = []
    for diary in diaries:
        item = analyses_by_diary.get(diary.id)
        ai_summary = _read_ai_summary(item.analyzed_data if item else None, diary.id)
        diary_text = (diary.content or "").strip()
        if diary.diary_date < start_date or diary.diary_date > end_date or not diary_text:
            continue
        if item is None or ai_summary is None:
            continue
        diary_inputs.append({
            "date": diary.diary_date,
            "ai_summary": ai_summary,
            "diary_text": diary_text,
            "diary_id": diary.id,
            "emotion": item.emotion if item else "Not specified",
            "emotion_rate": item.emotion_rate,
            "keywords": item.keywords if item else [],
        })
        valid_diary_ids.append(diary.id)
    _require_analyzable_diaries(len(diary_inputs))
    eligible_diary_count = len(diary_inputs)
    diary_inputs = select_weekly_diaries_by_emotion_rate(diary_inputs)
    valid_diary_ids = [row["diary_id"] for row in diary_inputs]
    user = db.get(User, user_id)
    profile = {}
    if user:
        if user.gender in {"male", "female"}:
            profile["gender"] = user.gender
        if user.birth_year and 1900 <= user.birth_year <= today_kst().year:
            profile["age"] = today_kst().year - user.birth_year
    # 분석 API 세션을 긴 OpenAI 요청 동안 점유하지 않는다.
    db.close()
    analysis = analyze_weekly_diaries(diary_inputs, profile)
    return {
        "start_date": start_date,
        "end_date": end_date,
        "diary_count": eligible_diary_count,
        "diary_ids": valid_diary_ids,
        "analysis": analysis,
        "source_diaries": [
            {
                "date": row["date"],
                "summary": row["ai_summary"],
                "emotion": row["emotion"],
                "emotion_rate": row["emotion_rate"],
                "keywords": row["keywords"],
            }
            for row in diary_inputs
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
            Diary.status == "completed",
            Diary.diary_date >= start_date,
            Diary.diary_date <= end_date,
        ).order_by(Diary.diary_date.asc())
    ).all()
    _require_minimum_diaries(len(diaries))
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
            "panel_results": [
                {"panel_number": number, "status": "queued", "retry_count": 0,
                 "error_message": None, "image_data_uri": None, "prompt": None}
                for number in range(1, 5)
            ],
            "image_url": None,
            "saved_comic_id": None,
        }
        _JOBS[job["job_id"]] = job
        _WEEK_JOBS[week_key] = job["job_id"]
        return dict(job)


def get_my_job(db: Session | None, user_id: uuid.UUID, job_id: uuid.UUID) -> dict:
    with _JOB_LOCK:
        job = _JOBS.get(job_id)
        if job is None or job["user_id"] != user_id:
            raise AppError("WEEKLY_COMIC_JOB_NOT_FOUND", "한주만화 작업을 찾을 수 없습니다.", 404)
        _expire_stale_job(job)
        return dict(job)


def get_panel_image(user_id: uuid.UUID, job_id: uuid.UUID, panel_number: int) -> tuple[bytes | None, str | None]:
    with _JOB_LOCK:
        job = _JOBS.get(job_id)
        if job is None or job.get("user_id") != user_id:
            raise AppError("WEEKLY_COMIC_JOB_NOT_FOUND", "한주만화 작업을 찾을 수 없습니다.", 404)
        if not 1 <= panel_number <= 4:
            raise AppError("WEEKLY_COMIC_PANEL_NOT_FOUND", "패널 번호가 올바르지 않습니다.", 404)
        panel = job.get("panel_results", [])[panel_number - 1]
        uri = panel.get("image_data_uri")
        if uri:
            from backend.app.services.storage_service import decode_image_data_uri
            data, mime, _ = decode_image_data_uri(uri)
            return data, mime
        if panel.get("status") == "succeeded" and job.get("image_url"):
            return None, job["image_url"]
        raise AppError("WEEKLY_COMIC_PANEL_NOT_READY", "이 패널은 아직 준비되지 않았습니다.", 409)


def _refresh_job_analysis(job_id: uuid.UUID) -> tuple[WeeklyComicAnalysis, list[dict], list[uuid.UUID], str, str | None, str]:
    """Reload latest diary/profile/theme data before a panel retry; never fall back on DB errors."""
    with _JOB_LOCK:
        job = _JOBS.get(job_id)
        if not job:
            raise ValueError("작업을 찾을 수 없습니다.")
        user_id, start_date, end_date = job["user_id"], job["start_date"], job["end_date"]
        theme_id = job["theme_id"]
        previous_analysis = WeeklyComicAnalysis.model_validate(job["analysis"])
        previous_sources = job.get("source_diaries", [])
        previous_signature = job.get("analysis_signature")

    db = SessionLocal()
    try:
        diaries = db.scalars(
            select(Diary).where(
                Diary.user_id == user_id, Diary.status == "completed",
                Diary.diary_date >= start_date, Diary.diary_date <= end_date,
            ).order_by(Diary.diary_date.asc(), Diary.created_at.asc())
        ).all()
        analyses = db.scalars(
            select(DiaryAnalysisResult).where(DiaryAnalysisResult.diary_id.in_([item.id for item in diaries]))
        ).all() if diaries else []
        by_diary = {item.diary_id: item for item in analyses}
        sources, diary_ids = [], []
        for diary in diaries:
            item = by_diary.get(diary.id)
            summary = _read_ai_summary(item.analyzed_data if item else None, diary.id, job_id)
            diary_text = (diary.content or "").strip()
            if not diary_text or item is None or summary is None:
                continue
            sources.append({
                "date": diary.diary_date,
                "ai_summary": summary,
                "diary_text": diary_text,
                "diary_id": diary.id,
                "emotion": item.emotion if item else "Not specified",
                "emotion_rate": item.emotion_rate,
                "keywords": item.keywords if item else [],
            })
            diary_ids.append(diary.id)
        _require_analyzable_diaries(len(sources))
        sources = select_weekly_diaries_by_emotion_rate(sources)
        diary_ids = [row["diary_id"] for row in sources]
        db_user = db.get(User, user_id)
        theme = db.get(Theme, theme_id)
        if theme is None or not (theme.type_style or "").strip():
            raise ValueError("선택한 테마를 찾을 수 없습니다.")
        profile = {}
        if db_user and db_user.gender in {"male", "female"}:
            profile["gender"] = db_user.gender
        if db_user and db_user.birth_year and 1900 <= db_user.birth_year <= today_kst().year:
            profile["age"] = today_kst().year - db_user.birth_year
        theme_style = theme.type_style
    finally:
        db.close()

    signature = _weekly_source_signature(sources, profile, theme_style, diary_ids)
    if signature == previous_signature:
        canonical_sources = previous_sources
        analysis = previous_analysis
    else:
        canonical_sources = sources
        analysis = analyze_weekly_diaries(canonical_sources, profile)
    return analysis, canonical_sources, diary_ids, signature, profile.get("gender"), theme_style


def retry_weekly_comic_panel(user_id: uuid.UUID, job_id: uuid.UUID, panel_number: int) -> None:
    if not 1 <= panel_number <= 4:
        raise AppError("WEEKLY_COMIC_PANEL_NOT_FOUND", "패널 번호가 올바르지 않습니다.", 404)
    with _JOB_LOCK:
        job = _JOBS.get(job_id)
        if job is None or job.get("user_id") != user_id:
            raise AppError("WEEKLY_COMIC_JOB_NOT_FOUND", "한주만화 작업을 찾을 수 없습니다.", 404)
        if job.get("status") in ("queued", "processing") and job.get("stage") != "retrying_panel":
            raise AppError("WEEKLY_COMIC_IN_PROGRESS", "현재 패널 생성이 진행 중입니다.", 409)
        panel = job.get("panel_results", [])[panel_number - 1]
        if not panel.get("prompt"):
            raise AppError("WEEKLY_COMIC_PANEL_NOT_READY", "다시 생성할 프롬프트가 없습니다.", 409)
        panel.update(status="processing", error_message=None)
        job.update(status="processing", stage="generating", error_message=None,
                    updated_at=datetime.now(timezone.utc))

    try:
        analysis, sources, diary_ids, signature, expected_gender, theme_style = _refresh_job_analysis(job_id)
        analysis, prompts, prompt_errors, panel_evidence, retry_prompts = _build_fact_checked_panel_prompts(
            analysis, sources, theme_style, job_id=job_id,
        )
        _log_panel_preflight_errors(job_id, prompt_errors)
    except Exception as error:
        logger.exception(
            "timestamp=%s stage=panel_retry_generation job_id=%s panel=%s error_type=%s file=weekly_comic_service.py function=retry_weekly_comic_panel message=%s",
            datetime.now(timezone.utc).isoformat(), job_id, panel_number, type(error).__name__, error,
        )
        with _JOB_LOCK:
            job = _JOBS.get(job_id)
            if job:
                panel = job["panel_results"][panel_number - 1]
                panel.update(status="failed", error_message="최신 일기·테마 정보를 다시 확인하지 못했습니다. 잠시 후 재시도해 주세요.")
                has_completed_panel = any(p.get("status") == "succeeded" for p in job["panel_results"])
                job.update(status="partial" if has_completed_panel else "failed",
                            stage="partial" if has_completed_panel else "failed",
                            error_message="최신 DB 확인에 실패해 새 이미지를 만들지 않았습니다.",
                            updated_at=datetime.now(timezone.utc))
        logger.warning("주간 만화 패널 재시도 전 최신 자료 조회 실패: job_id=%s error=%s", job_id, type(error).__name__)
        return

    with _JOB_LOCK:
        job = _JOBS[job_id]
        results = job["panel_results"]
        for index, new_prompt in enumerate(prompts):
            panel = results[index]
            prompt_changed = panel.get("prompt") != new_prompt
            if prompt_changed and panel.get("image_data_uri"):
                panel.update(status="failed", image_data_uri=None,
                             error_message="최신 일기 또는 테마 정보가 바뀌어 이 컷을 다시 생성해야 합니다.")
            panel["prompt"] = new_prompt or retry_prompts[index]
            if (index + 1) in prompt_errors:
                panel.update(status="failed", error_message=prompt_errors[index + 1])
        if prompts[panel_number - 1] is None:
            selected_error = prompt_errors.get(panel_number, "선택한 장면의 원문 사실 검증을 통과하지 못했습니다.")
            results[panel_number - 1].update(status="failed", error_message=selected_error)
        else:
            results[panel_number - 1].update(status="processing", error_message=None)
        job.update(analysis=analysis, source_diaries=sources, diary_ids=diary_ids,
                   scene_json=analysis.model_dump(mode="json"), analysis_signature=signature,
                   panel_evidence=panel_evidence,
                   final_prompt="\n".join(prompt for prompt in prompts if prompt),
                   updated_at=datetime.now(timezone.utc))
        prompt = prompts[panel_number - 1]
        retry_prompt = retry_prompts[panel_number - 1]
        source_for_panel = _weekly_sources_by_date(sources).get(
            analysis.panels[panel_number - 1].event_date.isoformat(),
            {},
        )

    if not prompt:
        if retry_prompt:
            with _JOB_LOCK:
                _JOBS[job_id]["panel_results"][panel_number - 1]["prompt"] = retry_prompt
        with _JOB_LOCK:
            job = _JOBS[job_id]
            any_success = any(item.get("image_data_uri") for item in job["panel_results"])
            job.update(status="partial" if any_success else "failed",
                       stage="partial" if any_success else "failed",
                       error_message="원문 사실 검증에 실패한 장면은 이미지 생성을 요청하지 않았습니다.",
                       updated_at=datetime.now(timezone.utc))
        return

    try:
        with SessionLocal() as credentials_db:
            credentials = _image_credentials(credentials_db, user_id)
        result = _PANEL_EXECUTOR.submit(
            _generate_image_after_preflight, prompt, credentials
        ).result()
        uri = normalize_weekly_comic_image(result.image_data_uri)
    except Exception as error:
        logger.exception(
            "timestamp=%s stage=panel_retry_generation job_id=%s panel=%s error_type=%s file=weekly_comic_service.py function=retry_weekly_comic_panel message=%s",
            datetime.now(timezone.utc).isoformat(), job_id, panel_number, type(error).__name__, error,
        )
        with _JOB_LOCK:
            job = _JOBS.get(job_id)
            if job:
                panel = job["panel_results"][panel_number - 1]
                job["generation_attempts"] = job.get("generation_attempts", 0) + 1
                job["api_retries"] = job.get("api_retries", 0) + getattr(error, "api_retries", 0)
                if panel.get("image_data_uri"):
                    panel.update(status="succeeded", error_message="다시 생성이 실패해 기존 성공 이미지를 유지했어요.")
                else:
                    panel.update(status="failed", retry_count=panel.get("retry_count", 0) + 1,
                                 error_message=error.message if isinstance(error, AppError) else image_failure_message(error))
                if all(p.get("image_data_uri") for p in job["panel_results"]):
                    job["image_data_uri"] = compose_square_comic([
                        square_panel_bytes(p["image_data_uri"]) for p in job["panel_results"]
                    ])
                    job.update(status="completed", stage="completed", error_message=None,
                               final_warning="다시 생성이 실패해 기존 성공 이미지를 유지했어요.")
                else:
                    has_completed_panel = any(p.get("image_data_uri") for p in job["panel_results"])
                    job.update(status="partial" if has_completed_panel else "failed",
                                stage="partial" if has_completed_panel else "failed",
                                error_message=error.message if isinstance(error, AppError) else image_failure_message(error))
                job["updated_at"] = datetime.now(timezone.utc)
        return
    panel_quality = None
    generation_attempts_for_panel = 1
    api_retries_for_panel = result.api_retries
    try:
        panel_review = review_weekly_comic_panel(
            uri,
            job["analysis"].panels[panel_number - 1],
            expected_gender,
            diary_summary=source_for_panel.get("ai_summary"),
            diary_original_text=source_for_panel.get("diary_text"),
        )
        panel_quality = panel_review.model_dump(mode="json")
        if _panel_review_needs_retry(panel_review, expected_gender):
            corrected_prompt = append_weekly_panel_visual_correction(prompt, panel_review.issue)
            if corrected_prompt != prompt:
                try:
                    corrected_result = _PANEL_EXECUTOR.submit(
                        _generate_image_after_preflight, corrected_prompt, credentials,
                    ).result()
                    generation_attempts_for_panel += 1
                    api_retries_for_panel += corrected_result.api_retries
                    corrected_uri = normalize_weekly_comic_image(corrected_result.image_data_uri)
                    corrected_review = review_weekly_comic_panel(
                        corrected_uri,
                        job["analysis"].panels[panel_number - 1],
                        expected_gender,
                        diary_summary=source_for_panel.get("ai_summary"),
                        diary_original_text=source_for_panel.get("diary_text"),
                    )
                    if _panel_review_defect_score(corrected_review, expected_gender) < _panel_review_defect_score(
                        panel_review, expected_gender,
                    ):
                        uri = corrected_uri
                        panel_quality = corrected_review.model_dump(mode="json")
                except Exception as correction_error:
                    logger.exception(
                        "timestamp=%s stage=panel_retry_visual_correction job_id=%s panel=%s error_type=%s file=weekly_comic_service.py function=retry_weekly_comic_panel message=%s; keeping first generated image",
                        datetime.now(timezone.utc).isoformat(), job_id, panel_number,
                        type(correction_error).__name__, correction_error,
                    )
    except Exception as review_error:
        panel_quality = {"status": "unavailable", "issue": str(review_error)}
        logger.exception(
            "timestamp=%s stage=panel_retry_quality_check job_id=%s panel=%s error_type=%s file=weekly_comic_quality.py function=review_weekly_comic_panel message=%s",
            datetime.now(timezone.utc).isoformat(), job_id, panel_number, type(review_error).__name__, review_error,
        )
    with _JOB_LOCK:
        job = _JOBS[job_id]
        panel = job["panel_results"][panel_number - 1]
        panel.update(status="succeeded", image_data_uri=uri,
                      retry_count=panel.get("retry_count", 0) + generation_attempts_for_panel, error_message=None,
                      quality_report=panel_quality)
        job["api_retries"] = job.get("api_retries", 0) + api_retries_for_panel
        job["generation_attempts"] = job.get("generation_attempts", 0) + generation_attempts_for_panel
        if all(item.get("image_data_uri") for item in job["panel_results"]):
            job["image_data_uri"] = compose_square_comic([
                square_panel_bytes(item["image_data_uri"]) for item in job["panel_results"]
            ])
            reports = [item.get("quality_report") for item in job["panel_results"]]
            job["quality_checked"] = any(r and r.get("status") != "unavailable" for r in reports)
            job["quality_passed"] = all(
                not r or r.get("status") == "unavailable" or (
                    r.get("core_event_matches", True) and not r.get("unsupported_major_event", False)
                    and r.get("gender_matches", True) and not r.get("text_or_bubbles_present", False)
                    and not r.get("person_body_cropped", False)
                ) for r in reports
            ) if job["quality_checked"] else None
            job["quality_report"] = {
                "status": "panel_generation_complete",
                "panels": [{"panel_number": item["panel_number"], "status": item["status"],
                            "retry_count": item["retry_count"], "quality": item.get("quality_report")}
                           for item in job["panel_results"]],
            }
            job.update(
                status="completed", stage="completed", error_message=None, image_url=None,
                final_warning=(
                    "원본 일기와의 자동 대조에서 차이가 남아 있어요. 장면은 생성했지만 다시 확인해 주세요."
                    if job["quality_passed"] is False else None
                ),
            )
        else:
            job.update(status="partial", stage="partial")
        job["updated_at"] = datetime.now(timezone.utc)


def queue_weekly_comic_panel_retry(user_id: uuid.UUID, job_id: uuid.UUID, panel_number: int) -> None:
    if not 1 <= panel_number <= 4:
        raise AppError("WEEKLY_COMIC_PANEL_NOT_FOUND", "패널 번호가 올바르지 않습니다.", 404)
    with _JOB_LOCK:
        job = _JOBS.get(job_id)
        if job is None or job.get("user_id") != user_id:
            raise AppError("WEEKLY_COMIC_JOB_NOT_FOUND", "한주만화 작업을 찾을 수 없습니다.", 404)
        if job.get("status") in ("queued", "processing"):
            raise AppError("WEEKLY_COMIC_IN_PROGRESS", "현재 패널 생성이 진행 중입니다.", 409)
        panel = job.get("panel_results", [])[panel_number - 1]
        if not panel.get("prompt"):
            raise AppError("WEEKLY_COMIC_PANEL_NOT_READY", "다시 생성할 프롬프트가 없습니다.", 409)
        panel.update(status="processing", error_message=None)
        job.update(status="processing", stage="retrying_panel", error_message=None,
                    updated_at=datetime.now(timezone.utc))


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
    story_override = _story_overrides_for_comics(db, [comic]).get(comic.id) if comic else None
    return {
        "start_date": start_date,
        "end_date": end_date,
        "diary_count": diary_count(db, user_id, start_date, end_date),
        "comic": _signed_comic(comic, summary_override=story_override) if comic else None,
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
    story_overrides = _story_overrides_for_comics(db, comics)
    return [
        _signed_comic(comic, signed.get(comic.img_url), story_overrides.get(comic.id))
        for comic in comics
    ]


def get_my_comic(db: Session, user_id: uuid.UUID, comic_id: uuid.UUID) -> WeeklyComic:
    comic = db.scalar(select(WeeklyComic).where(WeeklyComic.id == comic_id, WeeklyComic.user_id == user_id))
    if comic is None:
        raise AppError("WEEKLY_COMIC_NOT_FOUND", "한주만화를 찾을 수 없습니다.", 404)
    return comic


def has_active_job(db: Session, user_id: uuid.UUID, start_date: date) -> bool:
    job = _get_week_job(user_id, start_date)
    return bool(job and job["status"] in ("queued", "processing"))


def _assert_friend_access(db: Session, me_id: uuid.UUID, friend_id: uuid.UUID) -> None:
    is_friend = db.scalar(
        select(Friendship.id).where(
            Friendship.status == "accepted",
            ((Friendship.requester_id == me_id) & (Friendship.addressee_id == friend_id))
            | ((Friendship.requester_id == friend_id) & (Friendship.addressee_id == me_id)),
        )
    )
    if me_id == friend_id or is_friend is None:
        raise AppError("FRIEND_NOT_FOUND", "친구를 찾을 수 없습니다.", 404)


def get_friend_comics(db: Session, me_id: uuid.UUID, friend_id: uuid.UUID) -> list[dict]:
    _assert_friend_access(db, me_id, friend_id)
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
    story_overrides = _story_overrides_for_comics(db, comics)
    return [
        _signed_comic(comic, signed.get(comic.img_url), story_overrides.get(comic.id))
        for comic in comics
    ]


def get_friend_comic(db: Session, me_id: uuid.UUID, friend_id: uuid.UUID, comic_id: uuid.UUID) -> WeeklyComic:
    _assert_friend_access(db, me_id, friend_id)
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
    week_key = (comic.user_id, comic.start_date)
    db.delete(comic)
    db.commit()
    # The process-local job is also a cache for /week restoration. Remove it so a
    # deleted comic cannot reappear from a stale completed job or block recreation.
    with _JOB_LOCK:
        job_id = _WEEK_JOBS.get(week_key)
        job = _JOBS.get(job_id) if job_id else None
        if job and job.get("saved_comic_id") == comic.id:
            _JOBS.pop(job_id, None)
            _WEEK_JOBS.pop(week_key, None)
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


def _generate_image_after_preflight(prompt: str, credentials: tuple[str, str] | None = None):
    """프롬프트 검증에 통과한 경우에만 유료 이미지 API를 호출한다."""
    prompt_length = validate_weekly_comic_prompt(prompt)
    logger.info(
        "weekly_comic_prompt_length=%s weekly_comic_prompt_limit=%s weekly_comic_prompt_valid=True",
        prompt_length,
        MAX_IMAGE_PROMPT_LENGTH,
    )
    return generate_image_with_retries(prompt, credentials=credentials)


def _build_fact_checked_panel_prompts(
    analysis: WeeklyComicAnalysis,
    sources: list[dict],
    theme_style: str,
    job_id: uuid.UUID | None = None,
) -> tuple[WeeklyComicAnalysis, list[str | None], dict[int, str], list[dict], list[str | None]]:
    """Build prompts with their private diary evidence and gate each one before image generation."""
    entries_by_date = {}
    for source in sources:
        entries = source.get("diary_summaries") or [source]
        for entry in entries:
            raw_date = entry.get("date") or source.get("date")
            if raw_date is None:
                continue
            event_date = raw_date.isoformat() if hasattr(raw_date, "isoformat") else str(raw_date)
            diary_text = str(entry.get("diary_text") or "").strip()
            if diary_text:
                entries_by_date[event_date] = {
                    **entry,
                    "date": event_date,
                    "diary_text": diary_text,
                    "diary_id": entry.get("diary_id") or source.get("diary_id"),
                    "summary": entry.get("summary") or entry.get("ai_summary") or "",
                    "emotion": entry.get("emotion") or entry.get("analyzed_emotion") or "Not specified",
                    "keywords": entry.get("keywords") or entry.get("analyzed_keywords") or [],
                }
    prompts: list[str | None] = [None] * 4
    retry_prompts: list[str | None] = [None] * 4
    errors: dict[int, str] = {}
    evidence_rows: list[dict] = []
    candidates: list[dict] = []
    candidate_by_number: dict[int, dict] = {}

    for panel in analysis.panels:
        number = panel.panel_number
        event_date = panel.event_date.isoformat()
        source = entries_by_date.get(event_date)
        if source is None or not source.get("diary_text", "").strip():
            errors[number] = "이 장면에 연결할 일기 원문을 찾지 못했습니다."
            continue
        try:
            prompt = build_weekly_panel_prompt(analysis, number, theme_style)
            validate_weekly_comic_prompt(prompt)
        except ValueError as error:
            logger.exception(
                "timestamp=%s stage=prompt_build job_id=%s panel=%s error_type=%s file=weekly_comic_service.py function=_build_fact_checked_panel_prompts message=%s",
                datetime.now(timezone.utc).isoformat(), job_id, number, type(error).__name__, error,
            )
            errors[number] = str(error)
            continue
        candidate = {
            "panel_number": number,
            "diary_date": event_date,
            "source_diary_id": str(source.get("diary_id") or ""),
            "original_text": source["diary_text"],
            "ai_summary": source.get("summary", ""),
            "analyzed_emotion": source.get("emotion", "Not specified"),
            "analyzed_keywords": source.get("keywords", []),
            "trusted_protagonist_profile": analysis.protagonist_description,
            "prompt": prompt,
        }
        candidates.append(candidate)
        candidate_by_number[number] = candidate
        retry_prompts[number - 1] = prompt

    if candidates:
        try:
            verdicts = verify_weekly_panel_prompts(candidates)
        except WeeklyComicQualityError as error:
            logger.exception(
                "timestamp=%s stage=prompt_fact_check job_id=%s error_type=%s file=weekly_comic_quality.py function=verify_weekly_panel_prompts message=%s",
                datetime.now(timezone.utc).isoformat(), job_id, type(error).__name__, error,
            )
            for candidate in candidates:
                errors[candidate["panel_number"]] = str(error)
            verdicts = []

        fixes: list[dict] = []
        fixed_analysis = analysis
        for verdict in verdicts:
            number = verdict.panel_number
            candidate = candidate_by_number[number]
            if verdict.verdict == "PASS":
                prompts[number - 1] = candidate["prompt"]
                retry_prompts[number - 1] = candidate["prompt"]
                evidence_rows.append({
                    "panel_number": number,
                    "diary_date": candidate["diary_date"],
                    "source_diary_id": candidate["source_diary_id"],
                    "supported_evidence": verdict.supported_evidence,
                })
            elif verdict.verdict == "FIX" and verdict.corrected_action:
                panels = list(fixed_analysis.panels)
                panels[number - 1] = panels[number - 1].model_copy(update={"action": verdict.corrected_action})
                fixed_analysis = fixed_analysis.model_copy(update={"panels": panels})
                try:
                    corrected_prompt = build_weekly_panel_prompt(fixed_analysis, number, theme_style)
                    validate_weekly_comic_prompt(corrected_prompt)
                except ValueError as error:
                    logger.exception(
                        "timestamp=%s stage=prompt_fix job_id=%s panel=%s error_type=%s file=weekly_comic_service.py function=_build_fact_checked_panel_prompts message=%s",
                        datetime.now(timezone.utc).isoformat(), job_id, number, type(error).__name__, error,
                    )
                    errors[number] = str(error)
                    continue
                corrected = {**candidate, "prompt": corrected_prompt}
                retry_prompts[number - 1] = corrected_prompt
                fixes.append(corrected)
            else:
                errors[number] = verdict.issue or "장면의 사실을 일기 원문에서 확인하지 못했습니다."

        if fixes:
            try:
                fixed_verdicts = verify_weekly_panel_prompts(fixes)
            except WeeklyComicQualityError as error:
                logger.exception(
                    "timestamp=%s stage=prompt_fact_recheck job_id=%s panels=%s error_type=%s file=weekly_comic_quality.py function=verify_weekly_panel_prompts message=%s",
                    datetime.now(timezone.utc).isoformat(), job_id,
                    [item["panel_number"] for item in fixes], type(error).__name__, error,
                )
                fixed_verdicts = []
                for candidate in fixes:
                    errors[candidate["panel_number"]] = str(error)
            for verdict in fixed_verdicts:
                candidate = next(item for item in fixes if item["panel_number"] == verdict.panel_number)
                number = verdict.panel_number
                if verdict.verdict == "PASS":
                    prompts[number - 1] = candidate["prompt"]
                    retry_prompts[number - 1] = candidate["prompt"]
                    evidence_rows.append({
                        "panel_number": number,
                        "diary_date": candidate["diary_date"],
                        "source_diary_id": candidate["source_diary_id"],
                        "supported_evidence": verdict.supported_evidence,
                    })
                else:
                    errors[number] = verdict.issue or "수정한 장면도 원문 사실 검증을 통과하지 못했습니다."

    return fixed_analysis if candidates else analysis, prompts, errors, evidence_rows, retry_prompts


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
        _require_minimum_diaries(len(diaries))

        db_user = db.get(User, user_id)
        cloudflare_credentials = _image_credentials(db, user_id)
        user_gender = db_user.gender if db_user and db_user.gender in {"male", "female"} else None

        analyses = db.scalars(
            select(DiaryAnalysisResult).where(
                DiaryAnalysisResult.diary_id.in_([diary.id for diary in diaries])
            )
        ).all()
        analyses_by_diary = {analysis.diary_id: analysis for analysis in analyses}

        db_diary_sources = []
        valid_diary_ids = []
        for diary in diaries:
            diary_analysis = analyses_by_diary.get(diary.id)
            ai_summary = _read_ai_summary(diary_analysis.analyzed_data if diary_analysis else None, diary.id, job_id)
            diary_text = (diary.content or "").strip()
            if diary.diary_date < start_date or diary.diary_date > end_date or not diary_text:
                continue
            if diary_analysis is None or ai_summary is None:
                continue
            db_diary_sources.append({
                "date": diary.diary_date,
                "ai_summary": ai_summary,
                "diary_text": diary_text,
                "diary_id": diary.id,
                "emotion": diary_analysis.emotion if diary_analysis else "Not specified",
                "emotion_rate": diary_analysis.emotion_rate,
                "keywords": diary_analysis.keywords if diary_analysis else [],
            })
            valid_diary_ids.append(diary.id)
        _require_analyzable_diaries(len(db_diary_sources))
        db_diary_sources = select_weekly_diaries_by_emotion_rate(db_diary_sources)
        valid_diary_ids = [row["diary_id"] for row in db_diary_sources]

        theme = db.get(Theme, theme_id)
        if theme is None or not (theme.type_style or "").strip():
            raise ValueError("생성 화면에서 선택한 테마를 찾을 수 없습니다.")

        profile = {}
        if user_gender:
            profile["gender"] = user_gender
        if db_user and db_user.birth_year and 1900 <= db_user.birth_year <= today_kst().year:
            profile["age"] = today_kst().year - db_user.birth_year

        # LLM/Flux/비전 요청 동안 DB 세션을 점유하지 않는다.
        db.close()
        db = None

        analysis_signature = _weekly_source_signature(db_diary_sources, profile, theme.type_style, valid_diary_ids)
        canonical_sources = db_diary_sources
        # The user confirmed this scene plan before starting generation. Keep it
        # attached to the database-backed sources; the prompt fact check below
        # rejects any unsupported scene before an image API request.
        analysis = WeeklyComicAnalysis.model_validate(job["analysis"])
        if any(panel.event_date < start_date or panel.event_date > end_date for panel in analysis.panels):
            raise WeeklyComicAnalysisError("확정된 장면 날짜가 선택한 주간을 벗어났습니다.")
        # themes.type_style is the fixed English prompt stored for the selected DB theme.
        english_theme_style = theme.type_style
        job["source_diaries"] = canonical_sources
        _update_job(
            job_id,
            analysis=analysis,
            source_diaries=canonical_sources,
            diary_ids=valid_diary_ids,
            scene_json=analysis.model_dump(mode="json"),
            analysis_signature=analysis_signature,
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

        analysis, prompts, prompt_errors, panel_evidence, retry_prompts = _build_fact_checked_panel_prompts(
            analysis, canonical_sources, english_theme_style, job_id=job_id,
        )
        _log_panel_preflight_errors(job_id, prompt_errors)
        panel_results = job.get("panel_results") or []
        # All prompts are built and fact-checked before any paid image call starts.
        _update_job(job_id, panel_results=[
            {**panel_results[i], "status": "failed" if (i + 1) in prompt_errors else "queued",
             "prompt": prompts[i] or retry_prompts[i], "error_message": prompt_errors.get(i + 1)}
            for i in range(4)
        ], analysis=analysis, scene_json=analysis.model_dump(mode="json"), panel_evidence=panel_evidence)
        panel_sources_by_date = _weekly_sources_by_date(canonical_sources)

        if settings.use_mock_image:
            time.sleep(max(0.0, settings.mock_delay_seconds) / 2)
            image_url = settings.mock_image_url
            mock_panels = _JOBS[job_id]["panel_results"]
            for i in range(4):
                if prompts[i] is not None:
                    mock_panels[i].update(status="succeeded", error_message=None)
            _update_job(job_id, panel_results=mock_panels, image_url=image_url,
                        quality_report={"status": "skipped_mock"})
            if prompt_errors:
                failed = len(prompt_errors)
                _update_job(
                    job_id, status="partial" if failed < 4 else "failed",
                    stage="partial" if failed < 4 else "failed",
                    error_message=f"{failed}개 장면 프롬프트가 모델 제한을 통과하지 못했습니다.",
                )
                return
        else:
            def generate_panel(number: int, prompt: str):
                last_error = None
                retries = 0
                first_reviewed_candidate = None
                for panel_attempt in range(2):
                    try:
                        generated = _generate_image_after_preflight(prompt, cloudflare_credentials)
                    except ThemeGenerationError as error:
                        logger.exception(
                            "timestamp=%s stage=image_api job_id=%s panel=%s error_type=%s file=theme_image_generator.py function=generate_image_with_retries message=%s",
                            datetime.now(timezone.utc).isoformat(), job_id, number, type(error).__name__, error,
                        )
                        return number, None, panel_attempt, error.api_retries, image_failure_message(error), None
                    except Exception as error:
                        logger.exception(
                            "timestamp=%s stage=image_api job_id=%s panel=%s error_type=%s file=weekly_comic_service.py function=generate_panel message=%s",
                            datetime.now(timezone.utc).isoformat(), job_id, number, type(error).__name__, error,
                        )
                        return number, None, panel_attempt, getattr(error, "api_retries", 0), image_failure_message(error), None
                    try:
                        uri = normalize_weekly_comic_image(generated.image_data_uri)
                    except WeeklyComicImageError as error:
                        logger.exception(
                            "timestamp=%s stage=image_decode job_id=%s panel=%s error_type=%s file=weekly_comic_image.py function=normalize_weekly_comic_image message=%s",
                            datetime.now(timezone.utc).isoformat(), job_id, number, type(error).__name__, error,
                        )
                        last_error = error
                        if panel_attempt == 0:
                            continue
                        return number, None, panel_attempt, generated.api_retries, IMAGE_FAILURE_MESSAGES["image"], None
                    try:
                        panel_review = None
                        try:
                            panel_source = panel_sources_by_date.get(
                                analysis.panels[number - 1].event_date.isoformat(),
                                {},
                            )
                            panel_review = review_weekly_comic_panel(
                                uri,
                                analysis.panels[number - 1],
                                user_gender,
                                diary_summary=panel_source.get("ai_summary"),
                                diary_original_text=panel_source.get("diary_text"),
                            )
                        except Exception as review_error:
                            panel_review = None
                            logger.exception(
                                "timestamp=%s stage=panel_quality_check job_id=%s panel=%s error_type=%s file=weekly_comic_quality.py function=review_weekly_comic_panel message=%s",
                                datetime.now(timezone.utc).isoformat(), job_id, number,
                                type(review_error).__name__, review_error,
                            )
                        if panel_review and _panel_review_needs_retry(panel_review, user_gender) and panel_attempt == 0:
                            retries += generated.api_retries
                            first_reviewed_candidate = (uri, panel_review, generated.api_retries)
                            last_error = ValueError(panel_review.issue or "패널 품질 검증에서 수정 사항이 발견됐습니다.")
                            try:
                                prompt = append_weekly_panel_visual_correction(prompt, panel_review.issue)
                                prompts[number - 1] = prompt
                            except ValueError as correction_error:
                                logger.exception(
                                    "timestamp=%s stage=visual_retry_prompt job_id=%s panel=%s error_type=%s file=weekly_comic_prompt.py function=append_weekly_panel_visual_correction message=%s",
                                    datetime.now(timezone.utc).isoformat(), job_id, number,
                                    type(correction_error).__name__, correction_error,
                                )
                            continue
                        if first_reviewed_candidate:
                            first_uri, first_review, _ = first_reviewed_candidate
                            if panel_review is None:
                                selected_uri, selected_review = first_uri, first_review
                            else:
                                first_defects = _panel_review_defect_score(first_review, user_gender)
                                current_defects = _panel_review_defect_score(panel_review, user_gender)
                                selected_uri, selected_review = (
                                    (uri, panel_review) if current_defects < first_defects
                                    else (first_uri, first_review)
                                )
                            return number, selected_uri, 1, retries + generated.api_retries, None, selected_review.model_dump(mode="json")
                        return number, uri, panel_attempt, generated.api_retries + retries, None, (
                            panel_review.model_dump(mode="json") if panel_review else {"status": "unavailable"}
                        )
                    except Exception as error:
                        last_error = error
                        logger.exception(
                            "timestamp=%s stage=panel_processing job_id=%s panel=%s error_type=%s file=weekly_comic_service.py function=generate_panel message=%s",
                            datetime.now(timezone.utc).isoformat(), job_id, number, type(error).__name__, error,
                        )
                        retries += getattr(error, "api_retries", 0)
                return number, None, 1, retries, str(last_error), None

            futures = {
                _PANEL_EXECUTOR.submit(generate_panel, number, prompts[number - 1]): number
                for number in range(1, 5) if prompts[number - 1] is not None
            }
            _update_job(job_id, stage="generating")
            for future in as_completed(futures):
                number = futures[future]
                try:
                    number, uri, panel_attempt, panel_retries, error_text, panel_quality = future.result()
                except Exception as error:
                    logger.exception(
                        "timestamp=%s stage=parallel_result job_id=%s panel=%s error_type=%s file=weekly_comic_service.py function=run_weekly_comic_job message=%s",
                        datetime.now(timezone.utc).isoformat(), job_id, number, type(error).__name__, error,
                    )
                    uri, panel_attempt, panel_retries, error_text, panel_quality = (
                        None, 0, 0, "패널 생성 결과 처리에 실패했습니다.", None,
                    )
                index = number - 1
                with _JOB_LOCK:
                    current = _JOBS.get(job_id)
                    if not current or current["status"] != "processing":
                        return
                    results = current["panel_results"]
                    results[index].update(
                        status="succeeded" if uri else "failed",
                        image_data_uri=uri,
                        retry_count=panel_attempt,
                        error_message=None if uri else (error_text or "패널 생성에 실패했습니다.")[:300],
                        quality_report=panel_quality,
                    )
                    current["panel_results"] = results
                    current["generation_attempts"] = sum(
                        result.get("retry_count", 0) + 1
                        for result in results if result.get("status") in {"succeeded", "failed"}
                    )
                    current["api_retries"] = current.get("api_retries", 0) + panel_retries
                    current["stage"] = "generating"
                    current["updated_at"] = datetime.now(timezone.utc)
                if not uri:
                    logger.error(
                        "timestamp=%s stage=image_generation job_id=%s panel=%s error_type=PanelGenerationFailed file=weekly_comic_service.py function=run_weekly_comic_job message=%s",
                        datetime.now(timezone.utc).isoformat(), job_id, number, error_text,
                    )

            if not futures:
                _update_job(job_id, stage="validating")

            successful = [panel.get("image_data_uri") for panel in _JOBS[job_id]["panel_results"]]
            if all(successful):
                panel_bytes = [square_panel_bytes(uri) for uri in successful]
                image_data_uri = compose_square_comic(panel_bytes)
                completed_panels = _JOBS[job_id]["panel_results"]
                panel_reviews = [panel.get("quality_report") for panel in completed_panels]
                quality_checked = any(
                    report and report.get("status") != "unavailable" for report in panel_reviews
                )
                quality_passed = all(
                    not report or report.get("status") == "unavailable" or (
                        report.get("core_event_matches", True)
                        and not report.get("unsupported_major_event", False)
                        and report.get("gender_matches", True)
                        and not report.get("text_or_bubbles_present", False)
                        and not report.get("person_body_cropped", False)
                    )
                    for report in panel_reviews
                ) if quality_checked else None
                quality_report = {
                    "status": "panel_generation_complete",
                    "panels": [
                        {"panel_number": panel["panel_number"], "status": panel["status"],
                         "retry_count": panel["retry_count"], "quality": panel.get("quality_report")}
                        for panel in completed_panels
                    ],
                }
                if quality_passed is False:
                    final_warning = "일부 컷의 자동 검수에서 개선 항목이 남았지만, 읽을 수 있는 결과를 미리보기에 표시합니다."
                final_prompt = "\n".join(prompts)
                _update_job(job_id, stage="composing", image_data_uri=image_data_uri,
                            final_prompt=final_prompt, quality_report=quality_report)
            else:
                failed = sum(not value for value in successful)
                _update_job(
                    job_id, status="partial" if failed < 4 else "failed",
                    stage="partial" if failed < 4 else "failed",
                    error_message=_panel_failure_message(_JOBS[job_id]["panel_results"]),
                    generation_attempts=sum(p.get("retry_count", 0) + 1
                                            for p in _JOBS[job_id]["panel_results"]),
                    api_retries=_JOBS[job_id].get("api_retries", 0),
                )
                return

        if not image_data_uri and not image_url:
            raise ValueError("생성된 만화 이미지가 비어 있습니다.")

        with _JOB_LOCK:
            current_job = _JOBS.get(job_id, {})
            generation_attempts = current_job.get("generation_attempts", generation_attempts)
            api_retries = current_job.get("api_retries", api_retries)
            if not final_prompt:
                final_prompt = "\n".join(prompts)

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

        with _JOB_LOCK:
            failed_stage = _JOBS.get(job_id, {}).get("stage", "unknown")

        safe_message = "만화 생성 중 오류가 발생했어요. 설정과 연결 상태를 확인한 뒤 다시 시도해 주세요."

        if isinstance(error, AppError):
            safe_message = error.message

        if isinstance(error, (StorageError,)):
            safe_message = str(error)

        else:
            from backend.app.services.weekly_comic_analyzer import WeeklyComicAnalysisError

            if isinstance(error, ThemeGenerationError):
                with _JOB_LOCK:
                    prior_retries = _JOBS.get(job_id, {}).get("api_retries", 0)
                _update_job(
                    job_id,
                    api_retries=prior_retries + error.api_retries,
                )

            if isinstance(error, ThemeGenerationError):
                safe_message = image_failure_message(error)
            elif isinstance(error, WeeklyComicAnalysisError):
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
            "timestamp=%s stage=%s job_id=%s panel=all error_type=%s file=weekly_comic_service.py function=run_weekly_comic_job message=%s",
            datetime.now(timezone.utc).isoformat(), failed_stage, job_id, type(error).__name__, error,
        )

    finally:
        if db is not None:
            db.close()


def save_completed_job(db: Session, user_id: uuid.UUID, job_id: uuid.UUID) -> dict:
    """사용자가 저장을 눌렀을 때만 Storage 업로드와 기존 DB 저장을 수행한다."""
    job = get_my_job(db, user_id, job_id)
    if job.get("saved_comic_id"):
        return signed_comic_for_display(db, get_my_comic(db, user_id, job["saved_comic_id"]))
    if job.get("status") != "completed":
        raise AppError("WEEKLY_COMIC_NOT_READY", "만화 생성이 끝난 뒤 저장할 수 있습니다.", 409)

    image_data_uri = job.get("image_data_uri")
    image_url = job.get("image_url")
    stored_path = job.get("storage_path")
    if not image_data_uri and not stored_path and not image_url:
        raise AppError("WEEKLY_COMIC_IMAGE_MISSING", "저장할 미리보기 이미지가 없습니다. 다시 생성해 주세요.", 409)

    user_id = job["user_id"]
    start_date = job["start_date"]
    saved_path = stored_path or image_url
    if image_data_uri and not stored_path:
        try:
            stored = upload_image_data_uri(
                image_data_uri,
                object_path_prefix=f"weekly_comics/{user_id}/{start_date.isoformat()}",
            )
        except StorageConfigurationError as error:
            logger.exception(
                "timestamp=%s stage=storage_upload job_id=%s error_type=%s file=storage_service.py function=upload_image_data_uri message=%s",
                datetime.now(timezone.utc).isoformat(), job_id, type(error).__name__, error,
            )
            raise AppError("WEEKLY_COMIC_STORAGE_CONFIG", str(error), 503) from error
        except StorageError as error:
            logger.exception(
                "timestamp=%s stage=storage_upload job_id=%s error_type=%s file=storage_service.py function=upload_image_data_uri message=%s",
                datetime.now(timezone.utc).isoformat(), job_id, type(error).__name__, error,
            )
            raise AppError("WEEKLY_COMIC_STORAGE_UPLOAD", str(error), 502) from error
        saved_path = stored.storage_path
        _update_job(
            job_id,
            storage_path=stored.storage_path,
            image_url=stored.image_url,
            image_data_uri=None,
        )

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
    except Exception as error:
        db.rollback()
        # Keep the successful upload path in the in-memory job. A retry will only repeat DB save.
        logger.exception(
            "timestamp=%s stage=database_save job_id=%s error_type=%s file=weekly_comic_service.py function=save_completed_job message=%s",
            datetime.now(timezone.utc).isoformat(), job_id, type(error).__name__, error,
        )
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
            stored_job["source_diaries"] = []
            stored_job["diary_ids"] = []
            stored_job["final_prompt"] = None
            stored_job["stage"] = "saved"
            stored_job["updated_at"] = datetime.now(timezone.utc)
    if old_path and old_path != saved_path:
        _cleanup_orphan(old_path, saved_path)
    return result
