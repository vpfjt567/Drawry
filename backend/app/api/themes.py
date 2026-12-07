"""그림 테마 목록 API. 일기 작성 화면의 테마 선택에 쓴다 (로그인 필요 없음)."""
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.models.theme import Theme
from backend.app.schemas.theme import ThemeResponse

router = APIRouter(prefix="/themes", tags=["themes"])


@router.get("", response_model=list[ThemeResponse])
def list_themes(db: Session = Depends(get_db)) -> list[ThemeResponse]:
    themes = db.scalars(select(Theme).order_by(Theme.id)).all()
    return [ThemeResponse.model_validate(t) for t in themes]
