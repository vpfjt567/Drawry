"""저장 전 일기 그림 미리보기. DB에는 일일 생성 횟수만 기록하고 원고/이미지는 저장하지 않는다."""

import hashlib
import logging
import threading
import time
import uuid
from collections import OrderedDict
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.errors import AppError
from backend.app.models.theme import Theme
from backend.app.models.user import User
from backend.app.schemas.diary import DiaryAnalysis
from backend.app.services import image_pipeline
from backend.app.services.image_theme import build_diary_image_prompt
from backend.app.services.storage_service import StorageImageError, decode_image_data_uri
from backend.app.services.theme_image_generator import ThemeGenerationError
from backend.app.services.user_cloudflare_credentials import get_credentials as get_cloudflare_credentials

logger = logging.getLogger(__name__)
DRAFT_TTL = timedelta(minutes=30)
MAX_CACHED_DRAFTS = 12


@dataclass(frozen=True)
class DiaryImageDraft:
    preview_id: str
    user_id: uuid.UUID
    content_hash: str
    image_data_uri: str | None
    image_url: str | None
    analysis: DiaryAnalysis
    usage_date: date
    created_at: datetime


_drafts: OrderedDict[str, DiaryImageDraft] = OrderedDict()
_drafts_lock = threading.Lock()
_refunded_drafts: set[str] = set()


def _content_hash(content: str) -> str:
    return hashlib.sha256(content.strip().encode("utf-8")).hexdigest()


def _prune_expired(now: datetime) -> None:
    expired = [key for key, draft in _drafts.items() if now - draft.created_at > DRAFT_TTL]
    for key in expired:
        _drafts.pop(key, None)
        _refunded_drafts.discard(key)


def get_image_usage(db: Session, user_id: uuid.UUID) -> dict:
    used = image_pipeline.get_today_usage(db, user_id)
    limit = max(0, settings.daily_image_limit)
    return {
        "used": used,
        "limit": limit,
        "remaining": max(0, limit - used),
        "usage_date": image_pipeline.today_kst(),
    }


def create_image_preview(db: Session, user: User, content: str, theme_id: int | None = None) -> dict:
    content = content.strip()
    if not content:
        raise AppError("DIARY_CONTENT_REQUIRED", "일기 내용을 입력해 주세요.", status_code=422)
    if len(content) > 1000:
        raise AppError("DIARY_CONTENT_TOO_LONG", "일기 내용은 1,000자까지 입력할 수 있어요.", status_code=422)

    with _drafts_lock:
        now = datetime.now(timezone.utc)
        _prune_expired(now)
        if len(_drafts) >= MAX_CACHED_DRAFTS:
            raise AppError("IMAGE_PREVIEW_BUSY", "저장 대기 중인 그림이 많아요. 기존 작성 창을 닫고 다시 시도해 주세요.", 503)

    selected_theme_id = theme_id if theme_id is not None else user.theme_id
    theme = db.get(Theme, selected_theme_id) if selected_theme_id is not None else None
    if theme is None:
        raise AppError("DIARY_THEME_REQUIRED", "그림 테마를 선택해 주세요.", status_code=422)
    if not theme.type_style.strip():
        raise AppError("DIARY_THEME_INVALID", "선택한 그림체를 지금 쓸 수 없어요. 다른 그림체를 골라 주세요.", status_code=422)

    try:
        analysis, safety_flag = image_pipeline._analyze(content)
    except image_pipeline.PipelineError as error:
        # 거절(내용이 비었거나 너무 김)은 다시 시도해도 같으므로 내용 수정을 안내하고, 그 밖은 일시적 실패로 안내한다
        if error.code == image_pipeline.ERR_ANALYSIS_REJECTED:
            raise AppError(
                "DIARY_ANALYSIS_FAILED", "일기 내용을 분석할 수 없어요. 내용이 너무 길지 않은지 확인해 주세요.", 422
            ) from error
        raise AppError("DIARY_ANALYSIS_FAILED", "일기 분석을 완료하지 못했어요. 잠시 후 다시 시도해 주세요.", 502) from error
    try:
        final_prompt = build_diary_image_prompt(
            analysis.image_prompt,
            theme.img_type,
            theme.type_style,
            age=(datetime.now().year - user.birth_year) if user.birth_year is not None else None,
            gender=user.gender,
        )
    except ValueError as error:
        raise AppError("IMAGE_PROMPT_TOO_LONG", str(error), status_code=422) from error

    if safety_flag:
        raise AppError(
            "SAFETY_FLAGGED",
            "도움이 필요할 만큼 힘든 내용이 감지되어 그림 생성을 진행하지 않았어요. 안전한 사람이나 전문 상담 기관에 지금 도움을 요청해 주세요.",
            status_code=422,
        )

    usage_date = image_pipeline.today_kst()
    if not image_pipeline._consume_daily_quota(db, user.id, usage_date):
        raise AppError("DAILY_LIMIT_EXCEEDED", "오늘의 그림 생성 횟수를 모두 사용했어요.", status_code=429)

    image_data_uri: str | None = None
    image_url: str | None = None
    try:
        if settings.use_mock_image:
            time.sleep(max(0.0, settings.mock_delay_seconds) / 2)
            image_url = settings.mock_image_url
        else:
            from backend.app.services.theme_image_generator import generate_image

            credentials = get_cloudflare_credentials(db, user.id)
            image_data_uri = generate_image(final_prompt, credentials=credentials)
            decode_image_data_uri(image_data_uri)
    except Exception as error:
        try:
            image_pipeline._refund_daily_quota(db, user.id, usage_date)
        except Exception as refund_error:
            db.rollback()
            logger.error("이미지 생성 횟수 환불 실패: user_id=%s error=%s", user.id, type(refund_error).__name__)
        if isinstance(error, (ValueError, StorageImageError)):
            raise AppError("IMAGE_GENERATION_FAILED", "생성된 이미지 데이터가 올바르지 않아 그림을 만들지 못했어요.", 502) from error
        if isinstance(error, ThemeGenerationError):
            logger.warning(
                "일기 이미지 미리보기 생성 실패: user_id=%s error=%s detail=%s",
                user.id,
                type(error).__name__,
                str(error),
            )
        else:
            logger.warning("일기 이미지 미리보기 생성 실패: user_id=%s error=%s", user.id, type(error).__name__)
        raise AppError("IMAGE_GENERATION_FAILED", "그림을 만들지 못했어요. 잠시 후 다시 시도해 주세요.", 502) from error

    now = datetime.now(timezone.utc)
    preview_id = str(uuid.uuid4())
    draft = DiaryImageDraft(
        preview_id=preview_id,
        user_id=user.id,
        content_hash=_content_hash(content),
        image_data_uri=image_data_uri,
        image_url=image_url,
        analysis=analysis,
        usage_date=usage_date,
        created_at=now,
    )
    with _drafts_lock:
        _prune_expired(now)
        if len(_drafts) >= MAX_CACHED_DRAFTS:
            image_pipeline._refund_daily_quota(db, user.id, usage_date)
            raise AppError("IMAGE_PREVIEW_BUSY", "저장 대기 중인 그림이 많아요. 다시 시도해 주세요.", 503)
        _drafts[preview_id] = draft

    usage = get_image_usage(db, user.id)
    return {
        "preview_id": preview_id,
        "image_url": image_url,
        "image_data_uri": image_data_uri,
        "used_keywords": analysis.keywords,
        "remaining": usage["remaining"],
    }


def get_image_draft(preview_id: str, user_id: uuid.UUID, content: str) -> DiaryImageDraft:
    now = datetime.now(timezone.utc)
    with _drafts_lock:
        _prune_expired(now)
        draft = _drafts.get(preview_id)
    if draft is None:
        raise AppError("IMAGE_PREVIEW_EXPIRED", "그림 미리보기가 만료됐어요. 다시 생성해 주세요.", 409)
    if draft.user_id != user_id:
        raise AppError("IMAGE_PREVIEW_NOT_FOUND", "생성한 그림을 찾을 수 없어요. 그림을 다시 생성해 주세요.", 404)
    if draft.content_hash != _content_hash(content):
        raise AppError("IMAGE_PREVIEW_CONTENT_CHANGED", "일기 내용이 바뀌었어요. 그림을 다시 생성해 주세요.", 409)
    return draft


def discard_image_draft(preview_id: str, user_id: uuid.UUID) -> None:
    with _drafts_lock:
        draft = _drafts.get(preview_id)
        if draft is not None and draft.user_id == user_id:
            _drafts.pop(preview_id, None)


def save_analysis(db: Session, diary_id: uuid.UUID, draft: DiaryImageDraft) -> None:
    """분석 행은 사용자가 저장할 때에만 diaries_ai_analysis에 기록한다."""
    from backend.app.models.diary_analysis import DiaryAnalysisResult

    analysis = draft.analysis
    db.add(
        DiaryAnalysisResult(
            diary_id=diary_id,
            emotion=analysis.emotion.strip()[:20],
            emotion_rate=analysis.emotion_rate,
            keywords=analysis.keywords,
            analyzed_data={
                "ai_summaries": analysis.ai_summaries,
                "ai_review": analysis.ai_review,
            },
        )
    )


def mark_image_draft_saved(preview_id: str, user_id: uuid.UUID) -> None:
    discard_image_draft(preview_id, user_id)
    with _drafts_lock:
        _refunded_drafts.discard(preview_id)


def refund_image_draft_usage(db: Session, draft: DiaryImageDraft) -> None:
    """업로드/DB 저장에 실패한 경우 해당 미리보기의 횟수를 한 번만 돌려준다."""
    with _drafts_lock:
        if draft.preview_id in _refunded_drafts:
            return
        _refunded_drafts.add(draft.preview_id)
    try:
        image_pipeline._refund_daily_quota(db, draft.user_id, draft.usage_date)
    except Exception:
        with _drafts_lock:
            _refunded_drafts.discard(draft.preview_id)
        raise
