"""선택한 그림 테마를 기존 이미지 생성 프롬프트에 반영한다."""

IMAGE_THEME_PROMPTS = {
    "크레파스": "Crayon illustration style with bold waxy strokes, visible grain, and playful hand-drawn color texture.",
    "수채화": "Watercolor illustration style with translucent washes, soft pigment blooms, and subtle paper texture.",
    "웹툰": "Korean webtoon illustration style with clean expressive line art, polished cel shading, and vivid but balanced colors.",
    "색연필": "Colored pencil illustration style with fine directional strokes, layered pencil shading, and a lightly textured paper surface.",
}


def apply_image_theme(image_prompt: str, theme: str | None) -> str:
    """일기 분석 프롬프트에 선택한 테마를 덧붙인다.

    테마를 전달하지 않은 기존 호출은 기존 프롬프트를 그대로 유지한다.
    """
    if theme is None:
        return image_prompt

    try:
        theme_prompt = IMAGE_THEME_PROMPTS[theme]
    except KeyError as error:
        raise ValueError(f"지원하지 않는 그림 테마입니다: {theme}") from error

    return f"{image_prompt.rstrip()}\n\nVISUAL STYLE:\n{theme_prompt}"
