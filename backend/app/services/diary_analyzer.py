from backend.app.core.common import SYSTEM_ROLE,client, gpt_num_tokens, model
from backend.app.schemas.diary import DiaryAnalysis

MAX_INPUT_TOKENS = 8_000

def analyze_diary(content: str) -> DiaryAnalysis:
    content = content.strip()
    if not content:
        raise ValueError("일기 내용이 비어 있습니다.")

    token_count = gpt_num_tokens(content, model.basic)
    if token_count > MAX_INPUT_TOKENS:
        raise ValueError("일기가 너무 깁니다. 내용을 줄여서 다시 시도해 주세요.")

    response = client.responses.parse(
        model=model.advanced,
        instructions=(
            "사용자가 작성한 일기를 분석해 지정된 구조로 반환해. "
            "일기에 없는 사실이나 감정을 만들어내지 마. "
            "emotion은 반드시 다음 8개 값 중 하나만 반환해: 기쁨, 슬픔, 분노, 두려움, 혐오, 불안, 평온, 피로함. "
            "몸이나 마음이 지치고 피곤하거나 기운이 없는 상태는 불안이 아니라 피로함으로 분류해. "
            "일기에서 가장 두드러지는 감정 하나만 선택하고, 복수 감정·세부 감정·설명·수식어를 덧붙이지 마. 뚜렷한 감정이 없거나 일상이 편안하고 차분하면 평온을 선택해."
            "emotion_rate는 감정의 강도를 1~10 정수로 정해. "
            "emotion, keywords, ai_review는 한국어로 작성해. "
            "ai_review에는 일기에서 드러난 감정이나 상황에 대한 공감과 조언을 작성해. "
            "ai_review는 너가 일기 작성자의 친한 친구인 것 처럼 반말로 작성해"
            "image_prompt는 이미지 생성 모델이 잘 이해하도록 영어로 작성해. "
            "image_prompt에는 일기에 실제로 나온 분위기와 장면만 담아. "
            "image_prompt에는 일기의 핵심 감정이나 의미를 가장 잘 보여주는 대표 순간 하나만 선택해. "
            "image_prompt는 emotion과 emotion_rate를 시각적 분위기에 반영해. "
            "emotion은 장면의 분위기와 인물의 표정에 반영하고, "
            "emotion_rate가 높을수록 감정의 강도를 색감, 조명, 표정에 더 뚜렷하게 표현해. "
            "감정 표현이 일기 내용보다 과장되지 않도록 해. "
            "ai_summaries에는 일기 내용을 간결하게 요약해."
        ),
        input=content,
        text_format=DiaryAnalysis,
    )

    result = response.output_parsed
    if result is None:
        raise RuntimeError("분석 결과를 읽지 못했습니다.")

    return result
