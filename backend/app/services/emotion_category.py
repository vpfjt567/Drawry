"""AI가 자유 문장으로 쓴 감정(diaries_ai_analysis.emotion)을 드로리 표정 7가지 중 하나로 묶는다.

분류 (인사이드 아웃 모티브 + 평온, 2026-12-15 팀 결정 / 피로함은 2026-12-17 회의로 추가)
  joy(기쁨) / sadness(슬픔) / anger(분노) / fear(두려움) / disgust(혐오) / anxiety(불안) / tired(피로함) / calm(평온, 기본)
값은 프론트 이미지 파일 이름과 같다: /img/drori/{category}.svg

LLM이 "설렘", "뿌듯함"처럼 매번 다른 말을 쓰므로 단어 일부로 판단한다.
어디에도 맞지 않거나 감정이 없으면 calm(기본 표정).
"""

EMOTION_CATEGORIES = ("joy", "sadness", "anger", "fear", "disgust", "anxiety", "tired", "calm")
DEFAULT_CATEGORY = "calm"
# 화면 표시용 한글 이름 (감정 통계 등)
EMOTION_LABELS = {
    "joy": "기쁨",
    "sadness": "슬픔",
    "anger": "분노",
    "fear": "두려움",
    "disgust": "혐오",
    "anxiety": "불안",
    "tired": "피로함",
    "calm": "평온",
}

# 앞에 있는 분류부터 확인한다 (피로함·불안·두려움처럼 겹치기 쉬운 것을 먼저)
# 피로함을 맨 앞에 둔다: 예전에는 지친 일기도 불안으로 분류되던 것을 따로 떼어 낸 감정이라서
_KEYWORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("tired", ("피로", "피곤", "지침", "지쳤", "지친", "지쳐", "녹초", "기진", "탈진", "번아웃", "무기력", "나른", "졸림", "졸려")),
    ("anxiety", ("불안", "걱정", "초조", "긴장", "조급", "염려", "부담", "스트레스", "압박", "막막")),
    ("fear", ("두려", "무서", "무섭", "공포", "겁", "놀람", "놀라", "놀랐", "충격", "당황", "섬뜩")),
    ("disgust", ("혐오", "역겨", "불쾌", "싫", "거부감", "질림", "질렸", "메스꺼", "지겨", "구역")),
    ("anger", ("분노", "화남", "화가", "화났", "짜증", "분개", "억울", "열받", "빡", "불만", "원망", "격분", "답답")),
    ("sadness", ("슬픔", "슬프", "슬펐", "우울", "서운", "서러", "외로", "그리", "아쉬", "허전", "상실",
                 "눈물", "실망", "후회", "공허", "쓸쓸", "비참", "속상", "좌절", "괴로")),
    ("joy", ("기쁨", "기쁘", "기뻤", "행복", "즐거", "즐겁", "신남", "신나", "설렘", "설레", "뿌듯", "감사",
             "고마", "만족", "흐뭇", "사랑", "재미", "들뜸", "희망", "감동", "반가", "상쾌", "성취", "자랑", "기대")),
    ("calm", ("평온", "편안", "차분", "안정", "잔잔", "평범", "무난", "여유", "느긋")),
)


def to_emotion_category(emotion: str | None) -> str:
    if not emotion:
        return DEFAULT_CATEGORY
    text = emotion.strip().lower()
    if text in EMOTION_CATEGORIES:  # LLM이 영어 분류명으로 답한 경우
        return text
    for category, words in _KEYWORDS:
        if any(word in text for word in words):
            return category
    return DEFAULT_CATEGORY
