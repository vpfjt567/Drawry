from pydantic import BaseModel, Field

#분석결과 Json형식
class DiaryAnalysis(BaseModel):
    emotion: str = Field(description="일기에서 가장 두드러지는 감정")
    emotion_rate: int = Field(
        ge=1,
        le=10,
        description="감정의 강도. 1은 약함, 10은 매우 강함"
    )
    keywords: list[str]
    image_prompt: str
    ai_summaries: str
    ai_review: str