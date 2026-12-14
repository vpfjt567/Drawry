"""검증된 장면 JSON을 공통 프롬프트와 컷별 프롬프트로 결합한다."""

from backend.app.services.image_theme import MAX_IMAGE_PROMPT_LENGTH
from backend.app.schemas.weekly_comics import WeeklyComicAnalysis

PANEL_POSITIONS = ("TOP-LEFT", "TOP-RIGHT", "BOTTOM-LEFT", "BOTTOM-RIGHT")


def build_weekly_comic_prompt(
    analysis: WeeklyComicAnalysis,
    theme_name: str,
    theme_style: str,
    quality_corrections: list[str] | None = None,
) -> str:
    theme_name = theme_name.strip()[:100]
    theme_style = theme_style.strip()[:350]
    protagonist = analysis.protagonist_description.strip().rstrip(" .")
    if not theme_name or not theme_style:
        raise ValueError("DB에 저장된 테마 이름과 스타일이 필요합니다.")
    if len(analysis.panels) != 4:
        raise ValueError("한주만화는 장면 4개가 필요합니다.")
    if [panel.panel_number for panel in analysis.panels] != [1, 2, 3, 4]:
        raise ValueError("장면 번호는 1부터 4까지 순서대로 필요합니다.")

    def compose(style: str) -> str:
        common = (
            "Landscape comic page, 10:7; four equal 2x2 panels in reading order, clear borders. "
            "Depict only each panel's documented diary event; do not invent or replace details. "
            "Show each depicted person fully head-to-toe, all limbs visible inside the panel, with safe margins. "
            f"Protagonist: {protagonist}. "
            "Keep documented recurring people consistent; do not invent appearances. No writing, numbers, bubbles, logos, or watermark. "
            f"Style: {theme_name}; {style}.\r\n"
        )
        panel_prompts = []
        for panel, position in zip(analysis.panels, PANEL_POSITIONS, strict=True):
            action = panel.action.strip()
            visual_details = [action, panel.emotion, panel.mood, *panel.keywords]
            if any(any("\uac00" <= char <= "\ud7a3" for char in value) for value in visual_details):
                raise ValueError("이미지 생성 장면 프롬프트에 한국어가 포함되어 있습니다.")
            keywords = ", ".join(panel.keywords[:8])
            panel_prompts.append(
                f"{panel.panel_number} {position}: {action}. Emotion: {panel.emotion}, intensity {panel.emotion_intensity}/5; "
                f"visual mood: {panel.mood}. Key details: {keywords}."
            )
        correction_text = ""
        if quality_corrections:
            correction_text = (
                "\r\nFix only these visual defects; keep panel data unchanged: "
                + "; ".join(item[:70] for item in quality_corrections[:3])
                + "."
            )
        return common + "\r\n".join(panel_prompts) + correction_text

    if any("\uac00" <= char <= "\ud7a3" for char in theme_name + theme_style + analysis.protagonist_description):
        raise ValueError("이미지 생성 테마 프롬프트에 한국어가 포함되어 있습니다.")

    # Source-grounded scene details stay intact; only style text is shortened to fit.
    prompt = compose(theme_style)
    while len(prompt) > MAX_IMAGE_PROMPT_LENGTH and theme_style:
        overflow = len(prompt) - MAX_IMAGE_PROMPT_LENGTH
        theme_style = theme_style[:max(0, len(theme_style) - overflow)]
        prompt = compose(theme_style)
    if len(prompt) > MAX_IMAGE_PROMPT_LENGTH:
        raise ValueError(
            "영어 장면 설명을 포함한 이미지 프롬프트가 2,048자를 넘습니다. "
            "요약 또는 테마 설명 길이를 확인해 주세요."
        )
    return prompt
