"""글씨체 목록 API. 가입 설정·마이페이지의 글씨체 선택에 쓴다 (로그인 필요 없음, themes와 같은 방식).
선택한 글씨체 저장은 PATCH /api/v1/users/me 의 font_id.
"""
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.models.font import Font
from backend.app.schemas.font import FontResponse

router = APIRouter(prefix="/fonts", tags=["fonts"])


@router.get("", response_model=list[FontResponse])
def list_fonts(db: Session = Depends(get_db)) -> list[FontResponse]:
    fonts = db.scalars(select(Font).order_by(Font.id)).all()
    return [FontResponse.model_validate(f) for f in fonts]
