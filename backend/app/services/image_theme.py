"""테마 키워드 검증과 이미지 프롬프트 구성을 담당한다."""

STYLE_KEYWORDS = {
    "그림을 그리는 재료": ["크레파스", "수채화", "색연필", "파스텔", "유화"],
    "그림의 선과 느낌": ["굵고 선명한 선", "얇고 섬세한 선", "부드럽고 둥근 선", "거칠고 자유로운 선", "불규칙하고 자연스러운 선"],
    "일기 속 색감": ["따뜻하고 포근한 색감", "차분하고 은은한 색감", "밝고 선명한 색감", "부드러운 파스텔 색감", "깊고 차분한 빈티지 색감"],
    "그림에 담긴 질감": ["자연스러운 종이 질감", "거칠고 두꺼운 색칠 질감", "부드럽고 매끄러운 질감", "연필로 그린 듯한 질감", "붓 터치가 살아 있는 질감"],
    "일상의 모습 표현": ["단순하고 귀여운 형태", "둥글고 부드러운 형태", "자유롭고 과장된 형태", "자연스럽고 현실적인 형태", "섬세하고 정교한 묘사"],
    "그림체": ["웹툰"],
}

CATEGORY_DESCRIPTIONS = {
    "그림을 그리는 재료": "어떤 미술 재료로 그림을 표현할지",
    "그림의 선과 느낌": "그림을 구성하는 선을 어떤 방식으로 표현할지",
    "일기 속 색감": "그림 전체에 어떤 색감을 담을지",
    "그림에 담긴 질감": "그림 표면과 색칠을 어떤 느낌으로 표현할지",
    "일상의 모습 표현": "일기 속 인물과 사물을 어떤 형태와 세밀함으로 표현할지",
    "그림체": "웹툰처럼 특정한 시각 매체와 표현 형식",
}

ENGLISH_KEYWORDS = {
    "크레파스": "crayon",
    "수채화": "watercolor",
    "색연필": "colored pencil",
    "파스텔": "pastel",
    "유화": "oil painting",
    "굵고 선명한 선": "bold, crisp lines",
    "얇고 섬세한 선": "thin, delicate lines",
    "부드럽고 둥근 선": "soft, rounded lines",
    "거칠고 자유로운 선": "rough, free-flowing lines",
    "불규칙하고 자연스러운 선": "irregular, natural lines",
    "따뜻하고 포근한 색감": "warm, cozy colors",
    "차분하고 은은한 색감": "calm, subtle colors",
    "밝고 선명한 색감": "bright, vivid colors",
    "부드러운 파스텔 색감": "soft pastel colors",
    "깊고 차분한 빈티지 색감": "deep, muted vintage colors",
    "자연스러운 종이 질감": "natural paper texture",
    "거칠고 두꺼운 색칠 질감": "rough, thickly applied paint texture",
    "부드럽고 매끄러운 질감": "soft, smooth texture",
    "연필로 그린 듯한 질감": "pencil-drawn texture",
    "붓 터치가 살아 있는 질감": "visible, expressive brushstrokes",
    "단순하고 귀여운 형태": "simple, cute shapes",
    "둥글고 부드러운 형태": "round, soft shapes",
    "자유롭고 과장된 형태": "free, exaggerated shapes",
    "자연스럽고 현실적인 형태": "natural, realistic forms",
    "섬세하고 정교한 묘사": "fine, detailed rendering",
    "웹툰": "Korean webtoon illustration style",
}

ALL_KEYWORDS = {keyword for group in STYLE_KEYWORDS.values() for keyword in group}
MAX_IMAGE_PROMPT_LENGTH = 2048
DEFAULT_COMPOSITION = """Use a square composition (1:1 aspect ratio).
Keep the diary writer and the described action as the main focus.
Keep important scene objects and relevant background details visible.
Do not add people, text, letters, captions, or watermarks.
Preserve the scene details already present in the scene prompt."""
LEGACY_THEME_PROMPTS = {
    "크레파스": "Crayon illustration style with bold waxy strokes, visible grain, and playful hand-drawn color texture.",
    "수채화": "Watercolor illustration style with translucent washes, soft pigment blooms, and subtle paper texture.",
    "웹툰": "Korean webtoon illustration style with clean expressive line art, polished cel shading, and vivid but balanced colors.",
    "색연필": "Colored pencil illustration style with fine directional strokes, layered pencil shading, and a lightly textured paper surface.",
}


def validate_keywords(keywords: list[str]) -> list[str]:
    if not isinstance(keywords, list):
        raise ValueError("그림체 키워드는 목록으로 입력해야 합니다.")
    selected = []
    for keyword in keywords:
        if not isinstance(keyword, str) or keyword not in ALL_KEYWORDS:
            raise ValueError(f"지원하지 않는 그림체 키워드입니다: {keyword}")
        if keyword not in selected:
            selected.append(keyword)
    if not selected:
        raise ValueError("그림체 키워드를 하나 이상 선택해 주세요.")
    return selected


def build_image_prompt(scene_prompt: str, style_prompt: str, keywords: list[str]) -> str:
    selected_english = [ENGLISH_KEYWORDS[keyword] for keyword in keywords]
    prompt = "\n\n".join(
        (
            "DIARY SCENE:\n" + scene_prompt.strip(),
            "COMPOSITION RULES:\n" + DEFAULT_COMPOSITION,
            "VISUAL STYLE:\n" + style_prompt.strip(),
            "Selected style keywords: " + "; ".join(selected_english),
        )
    )
    if len(prompt) > MAX_IMAGE_PROMPT_LENGTH:
        raise ValueError(
            f"장면과 그림체를 합친 프롬프트가 {MAX_IMAGE_PROMPT_LENGTH}자를 초과했습니다. "
            "일기 내용이나 선택 키워드를 줄여 주세요."
        )
    return prompt


def apply_image_theme(image_prompt: str, theme: str | None) -> str:
    """기존 일기 분석 API의 단일 테마 입력을 호환한다."""
    if theme is None:
        return image_prompt
    try:
        style_prompt = LEGACY_THEME_PROMPTS[theme]
    except KeyError as error:
        raise ValueError(f"지원하지 않는 그림 테마입니다: {theme}") from error
    return f"{image_prompt.rstrip()}\n\nVISUAL STYLE:\n{style_prompt}"
