"""그림 테마 응답 형식."""
from pydantic import BaseModel, ConfigDict


class ThemeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    img_type: str  # 크레파스, 수채화 ...
    font: str | None
