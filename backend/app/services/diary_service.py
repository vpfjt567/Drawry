"""일기 CRUD 로직. 모든 조회는 user_id 조건을 걸어 본인 일기만 다룬다.
일기 본문(content)은 로그에 남기지 않는다.
"""
import uuid
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import and_, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.errors import AppError
from backend.app.core.safety import SAFETY_HELP
from backend.app.models.diary import Diary
from backend.app.models.theme import Theme
from backend.app.schemas.diaries import DiaryCreate, DiaryImageStatusResponse, DiaryUpdate
from backend.app.services import image_pipeline

KST = timezone(timedelta(hours=9))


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


def _check_theme(db: Session, theme_id: int | None) -> None:
    # 없는 테마 id면 외래키 에러(500) 대신 400으로 알려 준다
    if theme_id is not None and db.get(Theme, theme_id) is None:
        raise AppError("THEME_NOT_FOUND", "존재하지 않는 테마입니다.", status_code=400)


def create_diary(db: Session, user_id: uuid.UUID, body: DiaryCreate) -> Diary:
    if body.diary_date > _today_kst():
        raise AppError("INVALID_DIARY_DATE", "미래 날짜의 일기는 쓸 수 없습니다.", status_code=400)
    _check_theme(db, body.theme_id)

    diary = Diary(
        user_id=user_id,
        diary_date=body.diary_date,
        content=body.content,
        theme_id=body.theme_id,
        visibility=body.visibility,
    )
    db.add(diary)
    try:
        db.commit()
    except IntegrityError:
        # uq_diaries_user_date 위반 = 같은 날짜에 이미 일기가 있음
        db.rollback()
        raise AppError("DIARY_ALREADY_EXISTS", "이 날짜에는 이미 일기가 있습니다.", status_code=409)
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


def update_diary(db: Session, diary: Diary, body: DiaryUpdate) -> Diary:
    # 보낸 필드만 반영 (theme_id를 null로 보내면 테마 해제)
    if "theme_id" in body.model_fields_set:
        _check_theme(db, body.theme_id)
    for field in body.model_fields_set:
        value = getattr(body, field)
        if field in ("content", "visibility") and value is None:
            continue  # 필수 컬럼은 null로 바꾸지 않는다
        setattr(diary, field, value)
    # updated_at은 사용자가 일기를 고칠 때만 바꾼다 (그림 상태 변경과 구분하기 위해 모델에 onupdate 없음)
    diary.updated_at = func.now()
    db.commit()
    db.refresh(diary)
    return diary


def delete_diary(db: Session, diary: Diary) -> None:
    db.delete(diary)
    db.commit()


# ---------------------------------------------------------------- 그림 상태 · 재시도
def _stale_cutoff() -> datetime:
    return datetime.now(timezone.utc) - timedelta(minutes=settings.image_job_stale_minutes)


def _is_stale(diary: Diary) -> bool:
    """pending/processing인데 너무 오래 멈춰 있음 (서버 재시작 등으로 작업이 사라진 경우)."""
    if diary.image_status not in ("pending", "processing"):
        return False
    started = diary.image_started_at or diary.created_at
    return started is not None and started < _stale_cutoff()


def _is_retryable(diary: Diary) -> bool:
    if diary.image_status == "failed":
        return diary.image_error not in image_pipeline.NON_RETRYABLE_ERRORS
    return _is_stale(diary)


def to_image_status(diary: Diary) -> DiaryImageStatusResponse:
    flagged = diary.image_status == "failed" and diary.image_error == image_pipeline.ERR_SAFETY_FLAGGED
    return DiaryImageStatusResponse(
        diary_id=diary.id,
        image_status=diary.image_status,
        img_url=diary.img_url if diary.image_status == "done" else None,
        image_error=diary.image_error if diary.image_status == "failed" else None,
        retryable=_is_retryable(diary),
        safety_help=SAFETY_HELP if flagged else None,
    )


def request_image_retry(db: Session, user_id: uuid.UUID, diary_id: uuid.UUID) -> Diary:
    """실패했거나 멈춘 그림 작업을 pending으로 되돌린다. 실제 작업은 라우터가 백그라운드로 다시 건다."""
    diary = get_my_diary(db, user_id, diary_id)

    if diary.image_status == "done":
        raise AppError("IMAGE_ALREADY_DONE", "이미 그림이 완성된 일기입니다.", status_code=409)
    if diary.image_status == "failed" and diary.image_error in image_pipeline.NON_RETRYABLE_ERRORS:
        raise AppError("IMAGE_RETRY_NOT_ALLOWED", "이 일기는 그림을 다시 만들 수 없습니다.", status_code=409)
    if diary.image_status in ("pending", "processing") and not _is_stale(diary):
        raise AppError("IMAGE_IN_PROGRESS", "그림을 그리는 중입니다. 잠시만 기다려 주세요.", status_code=409)
    if image_pipeline.get_today_usage(db, user_id) >= settings.daily_image_limit:
        raise AppError(
            "DAILY_LIMIT_EXCEEDED",
            f"오늘 그림 생성 횟수({settings.daily_image_limit}회)를 모두 사용했습니다.",
            status_code=429,
        )

    # 조건부 UPDATE 한 번으로 상태를 바꾼다 → 재시도 버튼을 동시에 여러 번 눌러도 한 번만 통과
    result = db.execute(
        update(Diary)
        .where(
            Diary.id == diary.id,
            or_(
                Diary.image_status == "failed",
                and_(
                    Diary.image_status.in_(("pending", "processing")),
                    func.coalesce(Diary.image_started_at, Diary.created_at) < _stale_cutoff(),
                ),
            ),
        )
        .values(image_status="pending", image_error=None, img_url=None, image_started_at=func.now())
    )
    db.commit()
    if result.rowcount == 0:
        raise AppError("IMAGE_IN_PROGRESS", "그림을 그리는 중입니다. 잠시만 기다려 주세요.", status_code=409)
    db.refresh(diary)
    return diary
