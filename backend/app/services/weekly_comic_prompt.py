"""검증된 장면 JSON을 공통 프롬프트와 컷별 프롬프트로 결합한다."""

from backend.app.services.image_theme import MAX_IMAGE_PROMPT_LENGTH
from backend.app.schemas.weekly_comics import WeeklyComicAnalysis

PANEL_POSITIONS = ("TOP-LEFT", "TOP-RIGHT", "BOTTOM-LEFT", "BOTTOM-RIGHT")
EMOTION_STRENGTH = {
    1: "very subtle",
    2: "subtle",
    3: "moderate",
    4: "strong",
    5: "very strong",
}


def build_weekly_comic_prompt(
    analysis: WeeklyComicAnalysis,
    theme_name: str,
    theme_style: str,
    quality_corrections: list[str] | None = None,
) -> str:
    theme_name = theme_name.strip()[:50]
    theme_style = theme_style.strip()[:180]
    if not theme_name or not theme_style:
        raise ValueError("DB에 저장된 테마 이름과 스타일이 필요합니다.")
    if len(analysis.panels) != 4:
        raise ValueError("한주만화는 장면 4개가 필요합니다.")
    if [panel.panel_number for panel in analysis.panels] != [1, 2, 3, 4]:
        raise ValueError("장면 번호는 1부터 4까지 순서대로 필요합니다.")

    def compose(style: str) -> str:
        common = (
            "One landscape 10:7 page; four equal 2x2 panels in chronological reading order, clear borders. "
            "Draw only documented diary events; add no facts. Show emotions naturally through face, pose, gesture, color, and atmosphere. "
            "Keep people consistent and fully visible head-to-toe with all limbs inside safe margins. "
            "Crayon texture throughout. No text of any kind: no letters, words, numbers, fake glyphs, signs, labels, captions, logos, watermark, signature, or bubbles. "
            "Represent writing-related events only with nonverbal visual cues, never marks resembling writing. "
            f"Theme: {theme_name}; {style}. Protagonist: {analysis.protagonist_description[:80]}.\n"
        )
        panel_prompts = []
        for panel, position in zip(analysis.panels, PANEL_POSITIONS, strict=True):
            action = panel.action.strip()
            if any("\uac00" <= char <= "\ud7a3" for char in action):
                raise ValueError("이미지 생성 장면 프롬프트에 한국어가 포함되어 있습니다.")
            emotion = panel.emotion.strip()[:40]
            keyword_parts = []
            for keyword in panel.keywords:
                candidate = ", ".join([*keyword_parts, keyword])
                if len(candidate) > 40:
                    break
                keyword_parts.append(keyword)
            keywords = ", ".join(keyword_parts)
            if any("\uac00" <= char <= "\ud7a3" for char in emotion + keywords):
                raise ValueError("이미지 생성 감정·키워드 프롬프트에 한국어가 포함되어 있습니다.")
            panel_prompts.append(
                f"{position}: emotion {emotion}, {EMOTION_STRENGTH[panel.emotion_intensity]}; "
                f"keywords {keywords}; depict: {action[:120]}."
            )
        correction_text = ""
        if quality_corrections:
            correction_text = (
                "\nFix only these visual defects; keep panel data unchanged: "
                + "; ".join(item[:40] for item in quality_corrections[:3])
                + "."
            )
        return common + "\n".join(panel_prompts) + correction_text

    if any(
        "\uac00" <= char <= "\ud7a3"
        for char in theme_name + theme_style + analysis.protagonist_description
        + "".join(quality_corrections or [])
    ):
        raise ValueError("이미지 생성 프롬프트에 한국어가 포함되어 있습니다.")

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
