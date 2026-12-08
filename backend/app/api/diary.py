from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.models.theme import Theme
from backend.app.schemas.diary import DiaryAnalysis
from backend.app.services.diary_analyzer import analyze_diary
from backend.app.services.image_theme import build_diary_image_prompt

router = APIRouter(prefix="/diary", tags=["diary"])


class DiaryRequest(BaseModel):
    content: str = Field(min_length=1)
    theme: str | None = Field(default=None, min_length=1, max_length=20)


@router.post("/analyze", response_model=DiaryAnalysis)
def analyze_diary_endpoint(
    request: DiaryRequest,
    db: Session = Depends(get_db),
) -> DiaryAnalysis:
    try:
        analysis = analyze_diary(request.content)
        selected_theme = None
        if request.theme is not None:
            selected_theme = db.scalar(select(Theme).where(Theme.img_type == request.theme))
            if selected_theme is None:
                raise HTTPException(status_code=422, detail="등록되지 않은 그림 테마입니다.")
        return analysis.model_copy(
            update={
                "image_prompt": build_diary_image_prompt(
                    analysis.ai_summaries,
                    analysis.image_prompt,
                    selected_theme.img_type,
                    selected_theme.type_style,
                ) if selected_theme else analysis.image_prompt
            }
        )
    except HTTPException:
        raise
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except Exception as error:
        raise HTTPException(
            status_code=502,
            detail=str(error),
        ) from error
