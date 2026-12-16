"""검증된 장면 JSON을 공통 이미지 생성 제한인 2,048자 이내로 만든다."""

import re

from backend.app.services.image_theme import MAX_IMAGE_PROMPT_LENGTH
from backend.app.schemas.weekly_comics import WeeklyComicAnalysis

HANGUL_RE = re.compile(r"[\u1100-\u11ff\u3130-\u318f\uac00-\ud7af]")


def validate_weekly_comic_prompt(prompt: str) -> int:
    """실제 API에 보낼 문자열의 Python 문자 수를 검증한다."""
    prompt_length = len(prompt)
    if prompt_length > MAX_IMAGE_PROMPT_LENGTH:
        raise ValueError("한주만화 이미지 생성 프롬프트가 2,048자를 초과했습니다.")
    return prompt_length


def build_weekly_comic_prompt(
    analysis: WeeklyComicAnalysis,
    theme_name: str,
    theme_style: str,
    quality_corrections: list[str] | None = None,
) -> str:
    theme_name = re.sub(r"\s+", " ", theme_name).strip()[:100]
    protagonist = re.sub(r"\s+", " ", analysis.protagonist_description).strip().rstrip(" .")
    if not theme_style.strip():
        raise ValueError("DB에 저장된 테마 이름과 스타일이 필요합니다.")
    if len(analysis.panels) != 4:
        raise ValueError("한주만화는 장면 4개가 필요합니다.")
    if [panel.panel_number for panel in analysis.panels] != [1, 2, 3, 4]:
        raise ValueError("장면 번호는 1부터 4까지 순서대로 필요합니다.")

    def compose(corrections: list[str]) -> str:
        common = (
            "10:7 landscape; four equal 2x2 panels, clear borders. Preserve diary events; "
            "allow harmless background details. One DB theme across all panels: "
            f"{theme_style} "
            f"Author gender consistent; no invented traits: {protagonist}. "
            "Dates set order only; never render dates, text, numbers, bubbles, logos or watermark.\n"
        )
        panel_prompts = []
        for panel in analysis.panels:
            # action contains the English image instruction; display_summary is UI-only Korean text.
            action = re.sub(r"\s+", " ", panel.action).strip()
            action_folded = action.casefold()
            cues = ",".join(
                value.strip()[:24] for value in panel.keywords[:2]
                if value.strip() and value.strip().casefold() in action_folded
            )
            position_code = ("TL", "TR", "BL", "BR")[panel.panel_number - 1]
            extras = []
            if panel.emotion.casefold() not in {"", "not specified"}:
                extras.append(f"{panel.emotion[:30]}/{panel.emotion_intensity}")
            if cues:
                extras.append(f"keywords {cues}")
            panel_prompts.append(
                f"{panel.panel_number}{position_code} {panel.event_date.isoformat()}: {action}"
                + (f" ({'; '.join(extras)})" if extras else "")
            )
        correction_text = ""
        if corrections:
            correction_text = "\r\nFix only: " + "; ".join(item[:45] for item in corrections[:2]) + "."
        return common + "\r\n".join(panel_prompts) + correction_text

    source_text = theme_style + protagonist
    if HANGUL_RE.search(source_text):
        raise ValueError("이미지 생성 테마 프롬프트에 한국어가 포함되어 있습니다.")

    corrections = list(quality_corrections or [])
    prompt = compose(corrections)

    # Optional quality hints may be shortened; the DB theme and diary facts stay intact.
    while len(prompt) > MAX_IMAGE_PROMPT_LENGTH and corrections:
        corrections.pop()
        prompt = compose(corrections)

    validate_weekly_comic_prompt(prompt)
    return prompt


def build_weekly_panel_prompt(analysis: WeeklyComicAnalysis, panel_number: int, theme_style: str) -> str:
    """Build one independently generated square panel under the shared model limit."""
    if not 1 <= panel_number <= 4 or len(analysis.panels) != 4:
        raise ValueError("한주만화 패널 번호가 올바르지 않습니다.")
    panel = analysis.panels[panel_number - 1]
    prompt = (
        "Square single comic panel, one scene only. Preserve the recorded diary event and action; "
        "do not invent people or events. Keep the same protagonist identity and database gender; small appearance differences are allowed. "
        f"Recurring protagonist reference: {analysis.protagonist_description.strip()}. "
        f"Illustration style: {theme_style.strip()}. "
        f"Scene: {panel.action.strip()} Mood: {panel.emotion.strip()}, intensity {panel.emotion_intensity}. "
        f"Recorded people: {', '.join(panel.characters[:4]) or 'unspecified'}. "
        "Do not turn secondary analysis keywords into scene objects or events. "
        "Show full, naturally proportioned visible bodies when people appear; do not crop heads, hands, feet, or limbs. "
        "No text, letters, numbers, dates, logos, watermark, speech or thought bubbles."
    )
    if HANGUL_RE.search(theme_style) or HANGUL_RE.search(analysis.protagonist_description):
        raise ValueError("이미지 생성 테마 프롬프트에 한국어가 포함되어 있습니다.")
    validate_weekly_comic_prompt(prompt)
    return prompt


def append_weekly_panel_visual_correction(prompt: str, issue: str | None) -> str:
    """Use visual-review feedback in the single allowed image retry, within API limit."""
    prefix = " Visual correction: Fix this mismatch while preserving the diary event: "
    available = MAX_IMAGE_PROMPT_LENGTH - len(prompt) - len(prefix)
    if available <= 0:
        return prompt
    correction = re.sub(r"\s+", " ", issue or "Make the recorded event and people clearly visible.").strip()
    corrected_prompt = prompt + prefix + correction[:available]
    validate_weekly_comic_prompt(corrected_prompt)
    return corrected_prompt
