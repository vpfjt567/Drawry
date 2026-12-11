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
    theme_name = theme_name.strip()
    theme_style = theme_style.strip()
    if not theme_name or not theme_style:
        raise ValueError("DB에 저장된 테마 이름과 스타일이 필요합니다.")
    if len(analysis.panels) != 4:
        raise ValueError("한주만화는 장면 4개가 필요합니다.")
    if [panel.panel_number for panel in analysis.panels] != [1, 2, 3, 4]:
        raise ValueError("장면 번호는 1부터 4까지 순서대로 필요합니다.")

    def compose(style: str) -> str:
        common = (
            "One landscape comic page, 10:7; four equal panels, 2x2 in reading order, with clear gutters. "
            "Show only each panel's supplied event and keywords as its main subject; preserve their meaning, with no generic substitute or invented event. "
            "If a person appears, show the complete body head-to-toe, all limbs inside the panel, with safe margins; never crop. "
            "Keep the diarist's appearance consistent when present. Emotion affects expression, pose, and color. No text/date, bubbles, logos, or watermark. "
            f"Style: {theme_name}; {style}.\n"
        )
        panel_prompts = []
        for panel, position in zip(analysis.panels, PANEL_POSITIONS, strict=True):
            keywords = ", ".join(panel.keywords) or "none recorded"
            action = panel.action.strip()
            keyword_anchors_present = bool(panel.keywords) and all(
                keyword.casefold() in action.casefold()
                for keyword in panel.keywords
            )
            keyword_text = "" if keyword_anchors_present else f"keywords: {keywords}; "
            panel_prompts.append(
                f"{panel.panel_number} {position}: {panel.event_date.isoformat()}, "
                f"{panel.emotion} {panel.emotion_intensity}/5; {keyword_text}draw: {action}."
            )
        correction_text = ""
        if quality_corrections:
            correction_text = (
                "\nFix only these visual defects; keep panel data unchanged: "
                + "; ".join(quality_corrections[:6])
                + "."
            )
        return common + "\n".join(panel_prompts) + correction_text

    # 테마 설명은 사실 데이터와 장면 JSON보다 우선순위가 낮으므로 우선 축약한다.
    theme_style = theme_style[:600]
    prompt = compose(theme_style)
    while len(prompt) > MAX_IMAGE_PROMPT_LENGTH and len(theme_style) > 40:
        overflow = len(prompt) - MAX_IMAGE_PROMPT_LENGTH
        theme_style = theme_style[:max(40, len(theme_style) - overflow)]
        prompt = compose(theme_style)
    if len(prompt) > MAX_IMAGE_PROMPT_LENGTH:
        raise ValueError(
            "감정과 핵심 키워드를 모두 담은 이미지 프롬프트가 2,048자를 넘습니다. "
            "키워드 데이터 길이를 확인해 주세요."
        )
    return prompt
