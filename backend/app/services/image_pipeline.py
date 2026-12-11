"""일기 그림 생성 백그라운드 작업.

흐름: pending → processing → (AI 분석 저장) → (하루 횟수 차감) → 그림 생성 → done
      중간에 실패하면 failed + image_error(원인 코드)

- 일기 저장/재시도 API가 응답을 보낸 뒤 FastAPI BackgroundTasks로 run_image_job을 실행한다.
- 요청 DB 세션은 응답 후 닫히므로, 여기서는 세션을 새로 연다.
- 일기 본문은 로그에 남기지 않는다 (diary_id와 에러 코드만 기록).
"""
import logging
import time
import uuid
from datetime import date, datetime, timedelta, timezone

from pydantic import BaseModel, ValidationError
from sqlalchemy import func, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.database import SessionLocal, engine
from backend.app.models.diary import Diary
from backend.app.models.diary_analysis import DiaryAnalysisResult
from backend.app.models.image_usage import ImageGenerationUsage
from backend.app.models.theme import Theme
from backend.app.schemas.diary import DiaryAnalysis
from backend.app.services.image_theme import build_diary_image_prompt

logger = logging.getLogger(__name__)

KST = timezone(timedelta(hours=9))

# image_error에 저장하는 원인 코드 (프론트가 메시지를 고를 때 사용)
ERR_ANALYSIS_REJECTED = "ANALYSIS_REJECTED"  # 일기가 너무 길거나 비어 있음
ERR_ANALYSIS_FAILED = "ANALYSIS_FAILED"  # OpenAI 호출 실패
ERR_INVALID_ANALYSIS = "INVALID_ANALYSIS"  # LLM 출력이 약속한 형식과 다름
ERR_SAFETY_FLAGGED = "SAFETY_FLAGGED"  # 위기 신호 → 그림 대신 도움 기관 안내
ERR_DAILY_LIMIT = "DAILY_LIMIT_EXCEEDED"
ERR_PROMPT_TOO_LONG = "PROMPT_TOO_LONG"
ERR_IMAGE_NOT_READY = "IMAGE_STORAGE_NOT_READY"  # 실제 그림 + Storage 저장은 다음 단계에서 연결
ERR_THEME_NOT_FOUND = "THEME_NOT_FOUND"
ERR_INTERNAL = "INTERNAL_ERROR"

# 다시 시도해도 결과가 같은 실패 (재시도 API에서 막는다)
NON_RETRYABLE_ERRORS = {ERR_SAFETY_FLAGGED, ERR_ANALYSIS_REJECTED}

SAFETY_TEST_TAG = "#safety-test"  # 목업 모드에서 이 문구가 있으면 safety_flag=true로 흉내 낸다


class PipelineError(Exception):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def today_kst() -> date:
    return datetime.now(KST).date()


# ---------------------------------------------------------------- 진입점
def run_image_job(diary_id: uuid.UUID) -> None:
    """BackgroundTasks에서 호출. 예외를 밖으로 던지지 않고 failed로 기록한다."""
    if engine is None:
        logger.error("그림 작업 중단: DATABASE_URL 미설정 (diary_id=%s)", diary_id)
        return

    db = SessionLocal()
    try:
        _run(db, diary_id)
    except PipelineError as error:
        logger.info("그림 작업 실패: diary_id=%s code=%s", diary_id, error.code)
        _mark_failed(db, diary_id, error.code)
    except Exception as error:  # 예상 못 한 에러도 processing에 멈춰 있지 않게 failed 처리
        # 예외 메시지에 일기 내용이 섞일 수 있어 종류만 남긴다
        logger.error("그림 작업 오류: diary_id=%s error=%s", diary_id, type(error).__name__)
        _mark_failed(db, diary_id, ERR_INTERNAL)
    finally:
        db.close()


def _run(db: Session, diary_id: uuid.UUID) -> None:
    # 1) pending → processing 으로 '선점'. 같은 일기를 두 작업이 동시에 처리하지 않게 한다.
    claimed = db.execute(
        update(Diary)
        .where(Diary.id == diary_id, Diary.image_status == "pending")
        .values(image_status="processing", image_started_at=func.now(), image_error=None)
        .returning(Diary.user_id, Diary.content, Diary.theme_id)
    ).first()
    db.commit()
    if claimed is None:
        return  # 이미 다른 작업이 가져갔거나, 일기가 삭제됨
    user_id, content, theme_id = claimed

    # 2) AI 분석 (+ LLM 출력 검증)
    analysis, safety_flag = _analyze(content)
    theme = db.get(Theme, theme_id) if theme_id is not None else None
    if theme is None or not theme.type_style.strip():
        raise PipelineError(ERR_THEME_NOT_FOUND)
    try:
        final_prompt = build_diary_image_prompt(
            analysis.image_prompt,
            theme.img_type,
            theme.type_style,
        )
    except ValueError as error:
        raise PipelineError(ERR_PROMPT_TOO_LONG) from error
    _save_analysis(db, diary_id, analysis)

    # 3) 위기 신호면 그림을 만들지 않는다
    if safety_flag:
        raise PipelineError(ERR_SAFETY_FLAGGED)

    # 4) 하루 생성 횟수 차감 (비용이 드는 그림 생성 직전에)
    if not _consume_daily_quota(db, user_id):
        raise PipelineError(ERR_DAILY_LIMIT)

    # 5) 그림 생성 → URL
    img_url = _generate_image(final_prompt)

    # 6) 완료. processing일 때만 바꾼다 (그사이 재시도·삭제됐으면 덮어쓰지 않음)
    db.execute(
        update(Diary)
        .where(Diary.id == diary_id, Diary.image_status == "processing")
        .values(image_status="done", img_url=img_url, image_error=None)
    )
    db.commit()


def _mark_failed(db: Session, diary_id: uuid.UUID, code: str) -> None:
    try:
        db.rollback()
        db.execute(
            update(Diary)
            .where(Diary.id == diary_id, Diary.image_status == "processing")
            .values(image_status="failed", image_error=code)
        )
        db.commit()
    except Exception as error:
        logger.error("failed 기록 실패: diary_id=%s error=%s", diary_id, type(error).__name__)


# ---------------------------------------------------------------- 분석
def _analyze(content: str) -> tuple[DiaryAnalysis, bool | None]:
    if settings.use_mock_llm:
        time.sleep(settings.mock_delay_seconds / 2)
        return _mock_analysis(content)

    # 최형승 담당 모듈. OpenAI 클라이언트를 실제로 쓸 때만 불러온다.
    from backend.app.services.diary_analyzer import analyze_diary

    try:
        raw = analyze_diary(content)
    except ValueError as error:
        logger.warning(
            "일기 이미지 분석 거부: category=%s detail=%s",
            ERR_ANALYSIS_REJECTED,
            str(error)[:300],
        )
        raise PipelineError(ERR_ANALYSIS_REJECTED) from error
    except Exception as error:
        logger.warning(
            "일기 이미지 분석 호출 실패: category=%s exception=%s detail=%s",
            ERR_ANALYSIS_FAILED,
            type(error).__name__,
            str(error)[:500],
        )
        raise PipelineError(ERR_ANALYSIS_FAILED) from error
    try:
        return _validate_llm_output(raw)
    except PipelineError as error:
        logger.warning(
            "일기 이미지 분석 응답 검증 실패: category=%s",
            error.code,
        )
        raise


def _validate_llm_output(raw: object) -> tuple[DiaryAnalysis, bool | None]:
    """LLM 모듈과의 계약 검증. 필드 누락·타입 오류면 INVALID_ANALYSIS."""
    data = raw.model_dump() if isinstance(raw, BaseModel) else raw
    if not isinstance(data, dict):
        raise PipelineError(ERR_INVALID_ANALYSIS)

    # safety_flag는 아직 LLM 출력에 없다 (최형승 추가 예정). 없으면 None = '판단 안 함'
    safety_flag = data.get("safety_flag")
    if safety_flag is not None and not isinstance(safety_flag, bool):
        raise PipelineError(ERR_INVALID_ANALYSIS)

    try:
        analysis = DiaryAnalysis.model_validate(data)
    except ValidationError as error:
        raise PipelineError(ERR_INVALID_ANALYSIS) from error
    if not analysis.emotion.strip() or not analysis.image_prompt.strip():
        raise PipelineError(ERR_INVALID_ANALYSIS)
    return analysis, safety_flag


def _mock_analysis(content: str) -> tuple[DiaryAnalysis, bool | None]:
    analysis = DiaryAnalysis(
        emotion="평온",
        emotion_rate=3,
        keywords=["목업", "일상"],
        image_prompt="A cute character relaxing at a cozy desk by the window on a calm afternoon.",
        ai_summaries="(목업) 평범하고 잔잔한 하루를 보냈다.",
        ai_review="(목업) 오늘도 수고했어! 이런 잔잔한 하루도 소중하지.",
    )
    safety_flag = SAFETY_TEST_TAG in content
    return analysis, safety_flag


def _save_analysis(
    db: Session,
    diary_id: uuid.UUID,
    analysis: DiaryAnalysis,
) -> None:
    """diaries_ai_analysis에 저장이 필요한 분석 결과만 기록한다."""
    values = {
        "emotion": analysis.emotion.strip()[:20],
        "emotion_rate": analysis.emotion_rate,
        "keywords": analysis.keywords,
        "analyzed_data": {

            "image_prompt": final_prompt,
            "scene_prompt": analysis.image_prompt,
            "material": material,
            "ai_summaries": analysis.ai_summaries,    
            "ai_review": analysis.ai_review,
        },
    }
    stmt = pg_insert(DiaryAnalysisResult).values(id=uuid.uuid4(), diary_id=diary_id, **values)
    stmt = stmt.on_conflict_do_update(
        index_elements=[DiaryAnalysisResult.diary_id],
        set_={**values, "updated_at": func.now()},
    )
    db.execute(stmt)
    db.commit()


# ---------------------------------------------------------------- 횟수 제한
def get_today_usage(db: Session, user_id: uuid.UUID) -> int:
    usage = db.get(ImageGenerationUsage, (user_id, today_kst()))
    return usage.count if usage else 0


def _consume_daily_quota(
    db: Session,
    user_id: uuid.UUID,
    usage_date: date | None = None,
) -> bool:
    """하루 횟수를 1 올린다. 이미 한도면 올리지 않고 False. (동시 요청에도 한도를 넘지 않게 한 문장으로 처리)"""
    limit = settings.daily_image_limit
    if limit <= 0:
        return False
    usage_date = usage_date or today_kst()
    stmt = pg_insert(ImageGenerationUsage).values(user_id=user_id, usage_date=usage_date, count=1)
    stmt = stmt.on_conflict_do_update(
        index_elements=[ImageGenerationUsage.user_id, ImageGenerationUsage.usage_date],
        set_={"count": ImageGenerationUsage.count + 1},
        where=ImageGenerationUsage.count < limit,
    ).returning(ImageGenerationUsage.count)
    row = db.execute(stmt).first()
    db.commit()
    return row is not None


def _refund_daily_quota(db: Session, user_id: uuid.UUID, usage_date: date) -> None:
    """실패한 미리보기 생성의 예약 횟수를 돌려준다."""
    stmt = (
        update(ImageGenerationUsage)
        .where(
            ImageGenerationUsage.user_id == user_id,
            ImageGenerationUsage.usage_date == usage_date,
            ImageGenerationUsage.count > 0,
        )
        .values(count=ImageGenerationUsage.count - 1)
    )
    db.execute(stmt)
    db.commit()


# ---------------------------------------------------------------- 그림 생성
def _generate_image(prompt: str) -> str:
    if settings.use_mock_image:
        time.sleep(settings.mock_delay_seconds / 2)
        return settings.mock_image_url
    # 실제 생성(theme_image_generator, Cloudflare)은 base64를 돌려주므로
    # Supabase Storage 업로드까지 연결해야 DB에 URL을 넣을 수 있다 → 다음 단계
    raise PipelineError(ERR_IMAGE_NOT_READY)
