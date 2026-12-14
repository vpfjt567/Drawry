"""검증된 장면 JSON을 2,048자 이내의 이미지 프롬프트로 만든다."""

import re

from backend.app.services.image_theme import MAX_IMAGE_PROMPT_LENGTH
from backend.app.schemas.weekly_comics import WeeklyComicAnalysis

PANEL_POSITIONS = ("TOP-LEFT", "TOP-RIGHT", "BOTTOM-LEFT", "BOTTOM-RIGHT")
HANGUL_RE = re.compile(r"[\u1100-\u11ff\u3130-\u318f\uac00-\ud7af]")


def validate_weekly_comic_prompt(prompt: str) -> int:
    """실제 API에 보낼 문자열 기준으로 영어 및 Python 문자 수를 검증한다."""
    if HANGUL_RE.search(prompt):
        raise ValueError("이미지 생성 프롬프트는 영어로 작성해야 합니다.")
    prompt_length = len(prompt)
    if prompt_length > MAX_IMAGE_PROMPT_LENGTH:
        raise ValueError("이미지 생성 프롬프트가 2,048자를 초과했습니다.")
    return prompt_length


def _compact_style(style: str) -> str:
    style = re.sub(r"\s+", " ", style).strip(" ;,.\r\n")
    if not style:
        return ""
    parts = [part.strip(" ;,.\r\n") for part in re.split(r"[;\r\n]+", style)]
    unique = []
    seen = set()
    for part in parts:
        normalized = part.casefold()
        if part and normalized not in seen:
            unique.append(part)
            seen.add(normalized)
    return "; ".join(unique)


def build_weekly_comic_prompt(
    analysis: WeeklyComicAnalysis,
    theme_name: str,
    theme_style: str,
    quality_corrections: list[str] | None = None,
) -> str:
    theme_name = re.sub(r"\s+", " ", theme_name).strip()[:100]
    style_words = _compact_style(theme_style).split()
    protagonist = re.sub(r"\s+", " ", analysis.protagonist_description).strip().rstrip(" .")
    if not theme_name or not theme_style.strip():
        raise ValueError("DB에 저장된 테마 이름과 스타일이 필요합니다.")
    if len(analysis.panels) != 4:
        raise ValueError("한주만화는 장면 4개가 필요합니다.")
    if [panel.panel_number for panel in analysis.panels] != [1, 2, 3, 4]:
        raise ValueError("장면 번호는 1부터 4까지 순서대로 필요합니다.")

    def compose(style: str, corrections: list[str]) -> str:
        common = (
            "10:7 landscape; four equal 2x2 panels, clear borders. "
            "Use diary facts only; add no people, actions, objects, food or places. "
            "Keep key event visible; avoid accidental cropping. "
            f"Apply the selected theme identically across all four panels. Style: {theme_name}; {style}. "
            f"People consistent; no invented traits. {protagonist}. "
            "Emotion/keywords affect mood only. Source dates are context only; never draw dates. "
            "No writing, numbers, bubbles, dates, logos or watermark.\r\n"
        )
        panel_prompts = []
        for panel, position in zip(analysis.panels, PANEL_POSITIONS, strict=True):
            action = panel.action.strip()
            details = [action, panel.emotion, panel.mood, *panel.keywords]
            if any(HANGUL_RE.search(value) for value in details):
                raise ValueError("이미지 생성 장면 프롬프트에 한국어가 포함되어 있습니다.")
            action_folded = action.casefold()
            people_values = [
                name.strip()[:50] for name in panel.characters[:4]
                if name.strip() and name.strip().casefold() not in action_folded
            ]
            people = ",".join(people_values) or "only documented people"
            location = panel.location.strip()
            if not location or location.casefold() == "unspecified" or location.casefold() in action_folded:
                location = ""
            else:
                location = location[:45]
            cues = ",".join(
                value.strip()[:24] for value in panel.keywords[:2]
                if value.strip() and value.strip().casefold() in action_folded
            )
            mood = panel.mood.strip()[:28]
            panel_prompts.append(
                f"{panel.panel_number} {position} (source {panel.event_date.isoformat()}): {action}. "
                f"People:{people}; place:{location or 'from diary'}; emotion:{panel.emotion[:30]}/{panel.emotion_intensity}; "
                f"mood:{mood}; cues:{cues}."
            )
        correction_text = ""
        if corrections:
            correction_text = "\r\nFix only: " + "; ".join(item[:45] for item in corrections[:2]) + "."
        return common + "\r\n".join(panel_prompts) + correction_text

    source_text = theme_name + theme_style + protagonist
    if HANGUL_RE.search(source_text):
        raise ValueError("이미지 생성 테마 프롬프트에 한국어가 포함되어 있습니다.")

    compacted_style = " ".join(style_words)
    corrections = list(quality_corrections or [])
    prompt = compose(compacted_style, corrections)

    # Only optional style clauses and quality hints may be shortened; diary facts stay intact.
    while len(prompt) > MAX_IMAGE_PROMPT_LENGTH and corrections:
        corrections.pop()
        prompt = compose(compacted_style, corrections)
    while len(prompt) > MAX_IMAGE_PROMPT_LENGTH and style_words:
        style_words.pop()
        compacted_style = " ".join(style_words)
        prompt = compose(compacted_style, corrections)

    validate_weekly_comic_prompt(prompt)
    return prompt
