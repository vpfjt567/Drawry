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
