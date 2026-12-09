"""글씨체 응답 형식."""
from pydantic import BaseModel, ConfigDict


class FontResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    font_name: str  # 화면에 보여 줄 이름 (고운바탕, 프리텐다드 ...)
    font_family: str  # CSS font-family 값 (프론트가 이 이름으로 글꼴을 불러온다)
