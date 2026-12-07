from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from backend.app.schemas.diary import DiaryAnalysis
from backend.app.services.diary_analyzer import analyze_diary
from backend.app.services.image_theme import apply_image_theme

router = APIRouter(prefix="/diary", tags=["diary"])


class DiaryRequest(BaseModel):
    content: str = Field(min_length=1)
    theme: Literal["크레파스", "수채화", "색연필", "파스텔", "유화"] | None = None


@router.post("/analyze", response_model=DiaryAnalysis)
def analyze_diary_endpoint(request: DiaryRequest) -> DiaryAnalysis:
    try:
        analysis = analyze_diary(request.content)
        return analysis.model_copy(
            update={"image_prompt": apply_image_theme(analysis.image_prompt, request.theme)}
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except Exception as error:
        raise HTTPException(
            status_code=502,
            detail=str(error),
        ) from error
