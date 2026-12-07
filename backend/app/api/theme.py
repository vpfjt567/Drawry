"""그림 테마 키워드와 이미지 생성 API."""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from backend.app.services.diary_analyzer import analyze_diary
from backend.app.services.image_theme import (
    CATEGORY_DESCRIPTIONS,
    STYLE_KEYWORDS,
    build_image_prompt,
    validate_keywords,
)
from backend.app.services.theme_image_generator import (
    ThemeGenerationError,
    generate_image,
    generate_style_prompt,
)

router = APIRouter(prefix="/theme", tags=["theme"])


class ThemeImageRequest(BaseModel):
    content: str = Field(min_length=1, max_length=20_000)
    keywords: list[str] = Field(min_length=1, max_length=20)


@router.get("/options")
def get_theme_options() -> dict:
    return {"categories": STYLE_KEYWORDS, "descriptions": CATEGORY_DESCRIPTIONS}


@router.post("/generate")
def generate_theme_image_endpoint(request: ThemeImageRequest) -> dict:
    try:
        selected_keywords = validate_keywords(request.keywords)
        analysis = analyze_diary(request.content)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except Exception as error:
        raise HTTPException(status_code=502, detail="일기 장면 분석에 실패했습니다. OpenAI 설정을 확인해 주세요.") from error

    try:
        style_result = generate_style_prompt(selected_keywords)
        image_prompt = build_image_prompt(
            analysis.image_prompt,
            style_result["style_prompt"],
            selected_keywords,
        )
        image_data_uri = generate_image(image_prompt)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except ThemeGenerationError as error:
        raise HTTPException(status_code=502, detail=str(error)) from error

    return {
        "success": True,
        "image_data_uri": image_data_uri,
        "image_prompt": image_prompt,
        "style_prompt": style_result["style_prompt"],
        "used_keywords": style_result["used_keywords"],
        "warnings": style_result["warnings"],
        "emotion": analysis.emotion,
        "emotion_rate": analysis.emotion_rate,
        "ai_summaries": analysis.ai_summaries,
        "ai_review": analysis.ai_review,
    }
