"""일기 CRUD API. 모두 로그인 필수, 본인 일기만 접근 가능.
(일기 분석 API는 api/diary.py - 최형승 담당)
"""
import uuid
from datetime import date

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from backend.app.api.deps import get_current_db_user
from backend.app.core.database import get_db
from backend.app.models.user import User
from backend.app.schemas.diaries import DiaryCreate, DiaryListResponse, DiaryResponse, DiaryUpdate
from backend.app.services import diary_service

router = APIRouter(prefix="/diaries", tags=["diaries"])


@router.post("", response_model=DiaryResponse, status_code=status.HTTP_201_CREATED)
def create_diary(
    body: DiaryCreate,
    user: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
) -> DiaryResponse:
    """일기 저장. 같은 날짜에 이미 일기가 있으면 409."""
    diary = diary_service.create_diary(db, user.id, body)
    return DiaryResponse.model_validate(diary)


@router.get("", response_model=DiaryListResponse)
def list_diaries(
    date_from: date | None = Query(default=None, alias="from", description="시작 날짜 (포함)"),
    date_to: date | None = Query(default=None, alias="to", description="끝 날짜 (포함)"),
    page: int = Query(default=1, ge=1),
    size: int = Query(default=20, ge=1, le=100),
    user: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
) -> DiaryListResponse:
    """내 일기 목록 (최신 날짜 순)."""
    items, total = diary_service.list_my_diaries(db, user.id, date_from, date_to, page, size)
    return DiaryListResponse(
        items=[DiaryResponse.model_validate(d) for d in items], page=page, size=size, total=total
    )


@router.get("/{diary_id}", response_model=DiaryResponse)
def read_diary(
    diary_id: uuid.UUID,
    user: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
) -> DiaryResponse:
    return DiaryResponse.model_validate(diary_service.get_my_diary(db, user.id, diary_id))


@router.patch("/{diary_id}", response_model=DiaryResponse)
def update_diary(
    diary_id: uuid.UUID,
    body: DiaryUpdate,
    user: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
) -> DiaryResponse:
    """본문·테마·공개 범위 수정. 날짜는 바꿀 수 없다."""
    diary = diary_service.get_my_diary(db, user.id, diary_id)
    return DiaryResponse.model_validate(diary_service.update_diary(db, diary, body))


@router.delete("/{diary_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_diary(
    diary_id: uuid.UUID,
    user: User = Depends(get_current_db_user),
    db: Session = Depends(get_db),
) -> Response:
    diary = diary_service.get_my_diary(db, user.id, diary_id)
    diary_service.delete_diary(db, diary)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
