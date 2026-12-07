from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from backend.app.schemas.diary import DiaryAnalysis
from backend.app.services.diary_analyzer import analyze_diary

router = APIRouter(prefix="/diary", tags=["diary"])


class DiaryRequest(BaseModel):
    content: str = Field(min_length=1)


@router.post("/analyze", response_model=DiaryAnalysis)
def analyze_diary_endpoint(request: DiaryRequest) -> DiaryAnalysis:
    try:
        return analyze_diary(request.content)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    except Exception as error:
        raise HTTPException(
            status_code=502,
            detail=str(error),
        ) from error