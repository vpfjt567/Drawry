"""DB 테마 설명과 4개 사건을 단일 2×2 이미지 프롬프트로 구성한다."""

from backend.app.services.image_theme import MAX_IMAGE_PROMPT_LENGTH
from backend.app.schemas.weekly_comics import WeeklyComicAnalysis


def build_weekly_comic_prompt(analysis: WeeklyComicAnalysis, theme_name: str, theme_style: str) -> str:
    theme_name = theme_name.strip()
    theme_style = theme_style.strip()
    if not theme_name or not theme_style:
        raise ValueError("DB에 저장된 테마 이름과 스타일이 필요합니다.")
    panel_text = "\n".join(
        f"Panel {index}: {panel.scene.strip()}"
        for index, panel in enumerate(analysis.panels, start=1)
    )
    prompt = "\n\n".join(
        (
            f"Apply the selected database theme consistently to all panels.\nTHEME: {theme_name}\nSTYLE: {theme_style}",
            "Create exactly one square 1:1 comic page divided into a clean 2-by-2 grid. "
            "Reading order is top-left, top-right, bottom-left, bottom-right. "
            "Keep the same diary writer character design and clothing consistent in all panels. "
            "Use only the people, events, objects, and settings stated in the scenes. "
            "Do not add text, lettering, speech bubbles, captions, logos, or watermarks.",
            panel_text,
        )
    )
    if len(prompt) > MAX_IMAGE_PROMPT_LENGTH:
        raise ValueError(f"이미지 프롬프트는 {MAX_IMAGE_PROMPT_LENGTH}자를 넘을 수 없습니다.")
    return prompt
