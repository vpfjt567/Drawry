"""그림 테마 키워드와 이미지 생성 API."""

from fastapi import APIRouter, HTTPException
from typing import Literal

from pydantic import BaseModel, Field

from backend.app.services.diary_analyzer import analyze_diary
from backend.app.services.image_theme import (
    MATERIALS,
    MATERIAL_PROMPTS,
    build_image_prompt,
    validate_material,
)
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
    material: Literal["크레파스", "수채화", "색연필", "파스텔", "유화"]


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
def get_theme_options() -> dict:
    return {"materials": MATERIALS}


@router.post("/generate", response_model=ThemeImageResponse)
def generate_theme_image_endpoint(request: ThemeImageRequest) -> ThemeImageResponse:
    try:
        validate_storage_configuration()
    except StorageConfigurationError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error

    try:
        selected_material = validate_material(request.material)
        analysis = analyze_diary(request.content)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except Exception as error:
        raise HTTPException(status_code=502, detail="일기 장면 분석에 실패했습니다. OpenAI 설정을 확인해 주세요.") from error

    try:
        image_prompt = build_image_prompt(analysis.image_prompt, selected_material)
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
        material=selected_material,
        style_prompt=MATERIAL_PROMPTS[selected_material],
        used_keywords=analysis.keywords,
        emotion=analysis.emotion,
        emotion_rate=analysis.emotion_rate,
        ai_summaries=analysis.ai_summaries,
        ai_review=analysis.ai_review,
    )
