"""그림 테마 키워드와 이미지 생성 API."""

from fastapi import APIRouter, Depends, HTTPException

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.models.theme import Theme
from backend.app.services.diary_analyzer import analyze_diary
from backend.app.services.image_theme import build_diary_image_prompt
from backend.app.services.theme_image_generator import (
    ThemeGenerationError,
    generate_image,
)
from backend.app.services.storage_service import (
    StorageConfigurationError,
    StorageError,
    upload_image_data_uri,
    validate_storage_configuration,
)

router = APIRouter(prefix="/theme", tags=["theme"])


class ThemeImageRequest(BaseModel):
    content: str = Field(min_length=1, max_length=20_000)
    material: str = Field(min_length=1, max_length=20)


class ThemeImageResponse(BaseModel):
    success: bool
    storage_path: str
    image_url: str
    image_prompt: str
    material: str
    style_prompt: str
    used_keywords: list[str]
    emotion: str
    emotion_rate: int
    ai_summaries: str
    ai_review: str


@router.get("/options")
def get_theme_options(db: Session = Depends(get_db)) -> dict:
    themes = db.scalars(select(Theme).order_by(Theme.id)).all()
    return {"materials": [theme.img_type for theme in themes]}


@router.post("/generate", response_model=ThemeImageResponse)
def generate_theme_image_endpoint(
    request: ThemeImageRequest,
    db: Session = Depends(get_db),
) -> ThemeImageResponse:
    selected_theme = db.scalar(select(Theme).where(Theme.img_type == request.material))
    if selected_theme is None:
        raise HTTPException(status_code=422, detail="등록되지 않은 그림 테마입니다.")
    if not selected_theme.type_style.strip():
        raise HTTPException(status_code=422, detail="선택한 그림 테마의 스타일 설정이 비어 있습니다.")

    try:
        validate_storage_configuration()
    except StorageConfigurationError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error

    try:
        analysis = analyze_diary(request.content)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except Exception as error:
        raise HTTPException(status_code=502, detail="일기 장면 분석에 실패했습니다. OpenAI 설정을 확인해 주세요.") from error

    try:
        image_prompt = build_diary_image_prompt(
            analysis.ai_summaries,
            analysis.image_prompt,
            selected_theme.img_type,
            selected_theme.type_style,
        )
        image_data_uri = generate_image(image_prompt)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except ThemeGenerationError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error

    try:
        stored_image = upload_image_data_uri(image_data_uri)
    except StorageConfigurationError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error
    except StorageError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error

    return ThemeImageResponse(
        success=True,
        storage_path=stored_image.storage_path,
        image_url=stored_image.image_url,
        image_prompt=image_prompt,
        material=selected_theme.img_type,
        style_prompt=selected_theme.type_style,
        used_keywords=analysis.keywords,
        emotion=analysis.emotion,
        emotion_rate=analysis.emotion_rate,
        ai_summaries=analysis.ai_summaries,
        ai_review=analysis.ai_review,
    )
