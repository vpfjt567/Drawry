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
            "Create ONE finished landscape comic page, exact 10:7 ratio. "
            "Exactly four separate equal-size panels in a strict 2-column × 2-row grid, ordered top-left, top-right, bottom-left, bottom-right. "
            "Use clear borders and gutters; keep every panel within the 10:7 page. "
            "The only allowed recurring person is the diary-author avatar described below. Add no other person, object, place, event, or action unless a panel keyword explicitly names it. "
            "Express emotion through face, pose, color, and lighting in proportion to the supplied intensity; emotion never authorizes a new event. "
            "No dates, letters, numbers, captions, dialogue, speech bubbles, logos, or watermarks. "
            f"Same protagonist in every panel: {analysis.protagonist_description}. "
            f"Apply one consistent visual style throughout: {theme_name}, {style}.\n"
        )
        panel_prompts = []
        for panel, position in zip(analysis.panels, PANEL_POSITIONS, strict=True):
            keywords = ", ".join(panel.keywords) or "none recorded"
            characters = ", ".join(panel.characters) or "diary_author_avatar only"
            panel_prompts.append(
                f"PANEL {panel.panel_number} {position} | date={panel.event_date.isoformat()} | "
                f"emotion={panel.emotion} intensity={panel.emotion_intensity}/5 | keywords={keywords} | "
                f"characters={characters} | location={panel.location} | action={panel.action} | mood={panel.mood}."
            )
        correction_text = ""
        if quality_corrections:
            correction_text = (
                "\nQUALITY CORRECTIONS (change only these visual/layout defects; keep all panel facts and keywords unchanged): "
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
