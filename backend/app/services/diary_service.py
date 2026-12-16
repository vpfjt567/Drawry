"""일기 CRUD 로직. 모든 조회는 user_id 조건을 걸어 본인 일기만 다룬다.
일기 본문(content)은 로그에 남기지 않는다.
"""
import uuid
import logging
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import and_, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.core.errors import AppError
from backend.app.models.diary import Diary
from backend.app.models.diary_analysis import DiaryAnalysisResult
from backend.app.schemas.diaries import DiaryCreate, DiaryDraftSave, DiaryUpdate
from backend.app.services import image_pipeline
from backend.app.services.embedding_service import save_diary_embedding
from backend.app.services.diary_draft_service import save_analysis
from backend.app.services.notification_service import DIARY, notify_accepted_friends

KST = timezone(timedelta(hours=9))
logger = logging.getLogger(__name__)

def _today_kst() -> date:
    return datetime.now(KST).date()


def _not_found() -> AppError:
    # 남의 일기여도 '없음'으로 응답한다 (존재 여부를 알려 주지 않기 위해)
    return AppError("DIARY_NOT_FOUND", "일기를 찾을 수 없습니다.", status_code=404)


def get_my_diary(db: Session, user_id: uuid.UUID, diary_id: uuid.UUID) -> Diary:
    diary = db.scalar(select(Diary).where(Diary.id == diary_id, Diary.user_id == user_id))
    if diary is None:
        raise _not_found()
    return diary

#일기 생성 및 임베딩 데이터 저장
def create_diary(
    db: Session,
    user_id: uuid.UUID,
    body: DiaryCreate,
    *,
    diary_id: uuid.UUID,
    img_url: str | None,
    image_draft,
) -> Diary:
    """image_draft.analysis가 None이면(글만 저장 + 분석 실패) 분석·검색 벡터 없이 원문만 저장한다."""
    if body.diary_date > _today_kst():
        raise AppError("INVALID_DIARY_DATE", "미래 날짜의 일기는 쓸 수 없습니다.", status_code=400)
    diary = db.scalar(
        select(Diary).where(
            Diary.user_id == user_id,
            Diary.diary_date == body.diary_date,
            Diary.status == "draft",
        )
    )
    if diary is None:
        diary = Diary(id=diary_id, user_id=user_id, diary_date=body.diary_date)
        db.add(diary)
    diary.title = body.title
    diary.content = body.content
    diary.visibility = body.visibility
    diary.img_url = img_url
    diary.status = "completed"
    diary.font_id = body.font_id
    if diary.visibility:
        notify_accepted_friends(db, user_id, DIARY, diary.id)

    analysis = getattr(image_draft, "analysis", None)
    if analysis is not None:
        save_analysis(db, diary_id, image_draft)

    try:
        db.commit()
    except IntegrityError:
        # uq_diaries_user_date 위반 = 같은 날짜에 이미 일기가 있음
        db.rollback()
        raise AppError("DIARY_ALREADY_EXISTS", "이 날짜에는 이미 일기가 있습니다.", status_code=409)
    #임베딩 처리 시도 추가 (분석이 없으면 만들 재료가 없어 건너뜀)
    if analysis is not None:
        try:
            save_diary_embedding(
                db,
                diary_id,
                analysis.ai_summaries,
                analysis.ai_review,
            )
            db.commit()
        except Exception:
            db.rollback()
            logger.exception("일기 임베딩 저장 실패: diary_id=%s", diary_id)

    db.refresh(diary)
    return diary


def save_diary_draft(db: Session, user_id: uuid.UUID, body: DiaryDraftSave) -> Diary:
    """작성 화면을 나갈 때 원고를 날짜별 draft로 저장한다."""
    if body.diary_date > _today_kst():
        raise AppError("INVALID_DIARY_DATE", "미래 날짜의 일기는 쓸 수 없습니다.", status_code=400)

    diary = db.scalar(
        select(Diary).where(Diary.user_id == user_id, Diary.diary_date == body.diary_date)
    )
    if diary is not None and diary.status == "completed":
        raise AppError("DIARY_ALREADY_EXISTS", "이 날짜에는 이미 일기가 있습니다.", status_code=409)
    if diary is None:
        diary = Diary(
            id=uuid.uuid4(),
            user_id=user_id,
            diary_date=body.diary_date,
            title=body.title,
            content=body.content,
            visibility=body.visibility,
            img_url=None,
            status="draft",
            font_id=body.font_id,
        )
        db.add(diary)
    else:
        diary.title = body.title
        diary.content = body.content
        diary.visibility = body.visibility
        diary.status = "draft"
        diary.font_id = body.font_id
        diary.updated_at = func.now()
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise AppError("DIARY_ALREADY_EXISTS", "이 날짜의 일기를 저장하지 못했습니다. 다시 시도해 주세요.", status_code=409)
    db.refresh(diary)
    return diary

def list_my_diaries(
    db: Session,
    user_id: uuid.UUID,
    date_from: date | None,
    date_to: date | None,
    page: int,
    size: int,
) -> tuple[list[Diary], int]:
    conditions = [Diary.user_id == user_id]
    if date_from is not None:
        conditions.append(Diary.diary_date >= date_from)
    if date_to is not None:
        conditions.append(Diary.diary_date <= date_to)

    total = db.scalar(select(func.count()).select_from(Diary).where(*conditions)) or 0
    items = db.scalars(
        select(Diary)
        .where(*conditions)
        .order_by(Diary.diary_date.desc())
        .offset((page - 1) * size)
        .limit(size)
    ).all()
    return list(items), total


def list_my_diary_calendar(
    db: Session,
    user_id: uuid.UUID,
    date_from: date,
    date_to: date,
):
    """달력에 표시할 기간의 최소 필드만 날짜순으로 조회한다."""
    return db.execute(
        select(Diary.id, Diary.diary_date, Diary.title, Diary.status, Diary.img_url)
        .where(
            Diary.user_id == user_id,
            Diary.diary_date >= date_from,
            Diary.diary_date <= date_to,
        )
        .order_by(Diary.diary_date.asc())
    ).all()


def update_diary(db: Session, diary: Diary, body: DiaryUpdate, *, img_url: str | None = None, image_draft=None) -> Diary:
    was_public = diary.visibility
    content_changed = (
        "content" in body.model_fields_set
        and body.content is not None
        and body.content != diary.content
    )

    for field in body.model_fields_set:
        if field in ("image_preview_id", "remove_image"):
            continue
        value = getattr(body, field)
        if field in ("content", "visibility") and value is None:
            continue  # 필수 컬럼은 null로 바꾸지 않는다
        setattr(diary, field, value)

    if image_draft is not None:
        diary.img_url = img_url
    elif body.remove_image:
        # 텍스트 일기로 변경: DB의 그림 경로만 비운다 (Storage 파일은 저장이 끝난 뒤 API에서 지움)
        diary.img_url = None

    if not was_public and diary.visibility:
        notify_accepted_friends(db, diary.user_id, DIARY, diary.id)

    if content_changed:
        try:
            analysis = image_draft.analysis if image_draft is not None else image_pipeline._analyze(diary.content)[0]
        except image_pipeline.PipelineError as error:
            db.rollback()
            status_code = (
                422 if error.code == image_pipeline.ERR_ANALYSIS_REJECTED else 502
            )
            raise AppError(
                "DIARY_ANALYSIS_FAILED",
                "수정한 일기를 분석하지 못했습니다. 내용을 확인하고 다시 시도해 주세요.",
                status_code=status_code,
            ) from error
        except Exception as error:
            db.rollback()
            logger.exception("수정 일기 분석 실패: diary_id=%s", diary.id)
            raise AppError(
                "DIARY_ANALYSIS_FAILED",
                "수정한 일기를 분석하지 못했습니다. 잠시 후 다시 시도해 주세요.",
                status_code=502,
            ) from error

        analysis_result = db.scalar(
            select(DiaryAnalysisResult).where(DiaryAnalysisResult.diary_id == diary.id)
        )
        if analysis_result is None:
            analysis_result = DiaryAnalysisResult(
                diary_id=diary.id,
                emotion=analysis.emotion.strip()[:20],
                emotion_rate=analysis.emotion_rate,
                keywords=analysis.keywords,
                analyzed_data={},
            )
            db.add(analysis_result)
        else:
            analysis_result.emotion = analysis.emotion.strip()[:20]
            analysis_result.emotion_rate = analysis.emotion_rate
            analysis_result.keywords = analysis.keywords

        analysis_result.analyzed_data = {
            **(analysis_result.analyzed_data or {}),
            "ai_summaries": analysis.ai_summaries,
            "ai_review": analysis.ai_review,
            "image_prompt": analysis.image_prompt,
        }

        try:
            save_diary_embedding(
                db,
                diary.id,
                analysis.ai_summaries,
                analysis.ai_review,
            )
        except Exception as error:
            db.rollback()
            logger.exception("수정 일기 임베딩 저장 실패: diary_id=%s", diary.id)
            raise AppError(
                "DIARY_EMBEDDING_FAILED",
                "일기 검색 정보를 갱신하지 못했습니다. 잠시 후 다시 시도해 주세요.",
                status_code=502,
            ) from error

    # updated_at은 사용자가 일기를 고칠 때만 바꾼다 (그림 상태 변경과 구분하기 위해 모델에 onupdate 없음)
    diary.updated_at = func.now()
    db.commit()
    db.refresh(diary)
    return diary


def delete_diary(db: Session, diary: Diary) -> None:
    """일기 삭제. 삭제가 끝난 뒤 Storage의 그림 파일도 지운다 (실패해도 일기 삭제는 유지)."""
    img_url = diary.img_url
    db.delete(diary)
    db.commit()
    if img_url and not img_url.startswith(("http://", "https://", "data:")):
        from backend.app.services.storage_service import delete_storage_object

        try:
            delete_storage_object(img_url)
        except Exception as error:
            logger.warning("삭제한 일기의 그림 정리 실패: error=%s", type(error).__name__)


def to_image_status(diary: Diary) -> dict:
    """ERD에 이미지 상태 컬럼이 없어 저장된 img_url만으로 상태를 계산한다."""
    if diary.img_url:
        return {
            "diary_id": diary.id,
            "image_status": "done",
            "img_url": diary.img_url,
            "image_error": None,
            "retryable": False,
            "safety_help": None,
        }
    return {
        "diary_id": diary.id,
        "image_status": "failed",
        "img_url": None,
        "image_error": "IMAGE_NOT_AVAILABLE",
        "retryable": False,
        "safety_help": None,
    }
