"""일기 CRUD 로직. 모든 조회는 user_id 조건을 걸어 본인 일기만 다룬다.
일기 본문(content)은 로그에 남기지 않는다.
"""
import uuid
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.core.errors import AppError
from backend.app.models.diary import Diary
from backend.app.models.theme import Theme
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
