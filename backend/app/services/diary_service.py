"""일기 CRUD 로직. 모든 조회는 user_id 조건을 걸어 본인 일기만 다룬다.
일기 본문(content)은 로그에 남기지 않는다.
"""
import uuid
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import and_, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.core.errors import AppError
from backend.app.models.diary import Diary
from backend.app.schemas.diaries import DiaryCreate, DiaryUpdate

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


def create_diary(
    db: Session,
    user_id: uuid.UUID,
    body: DiaryCreate,
    *,
    diary_id: uuid.UUID,
    img_url: str,
    image_draft,
) -> Diary:
    if body.diary_date > _today_kst():
        raise AppError("INVALID_DIARY_DATE", "미래 날짜의 일기는 쓸 수 없습니다.", status_code=400)
    diary = Diary(
        id=diary_id,
        user_id=user_id,
        diary_date=body.diary_date,
        title=body.title,
        content=body.content,
        visibility=body.visibility,
        img_url=img_url,
    )
    db.add(diary)
    from backend.app.services.diary_draft_service import save_analysis

    save_analysis(db, diary_id, image_draft)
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
