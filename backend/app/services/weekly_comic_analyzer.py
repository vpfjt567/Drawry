"""주간 감정·키워드 데이터만으로 4컷 장면 JSON을 구성하고 검증한다."""

import json
import logging
import math
from datetime import date

from pydantic import ValidationError

from backend.app.core.common import client, gpt_num_tokens, model
from backend.app.core.config import settings
from backend.app.schemas.weekly_comics import WeeklyComicAnalysis, WeeklyComicAnalysisPanel

MAX_WEEKLY_INPUT_TOKENS = 16_000
logger = logging.getLogger(__name__)


class WeeklyComicAnalysisError(ValueError):
    """주간 감정·키워드 분석 결과를 안전하게 만들지 못했다."""


def _normalize_entries(entries: list[dict]) -> list[dict]:
    normalized = []
    for item in entries:
        event_date = item.get("date")
        if not isinstance(event_date, date):
            try:
                event_date = date.fromisoformat(str(event_date))
            except ValueError as error:
                raise WeeklyComicAnalysisError("주간 분석 날짜 형식이 올바르지 않습니다.") from error

        keywords = item.get("keywords") or []
        if isinstance(keywords, str):
            keywords = [keywords]
        keywords = list(dict.fromkeys(
            word.strip() for word in keywords if isinstance(word, str) and word.strip()
        ))
        try:
            emotion_rate = int(item.get("emotion_rate", 3))
        except (TypeError, ValueError):
            emotion_rate = 3
        if not 1 <= emotion_rate <= 5:
            emotion_rate = 3

        normalized.append({
            "date": event_date.isoformat(),
            "emotion": str(item.get("emotion") or "").strip()[:20],
            "emotion_rate": emotion_rate,
            "keywords": keywords,
        })
    normalized.sort(key=lambda item: item["date"])
    return normalized


def _four_chronological_groups(entries: list[dict]) -> list[list[dict]]:
    """주 전체 데이터를 날짜 순서대로 겹치지 않게 네 컷에 나눈다."""
    if not entries:
        raise WeeklyComicAnalysisError("분석할 감정·키워드 데이터가 없습니다.")
    if len(entries) < 4:
        return [[entries[min(index, len(entries) - 1)]] for index in range(4)]
    return [
        entries[index * len(entries) // 4:(index + 1) * len(entries) // 4]
        for index in range(4)
    ]


def _group_source(group: list[dict]) -> dict:
    emotions = list(dict.fromkeys(row["emotion"] for row in group if row["emotion"]))
    keywords = list(dict.fromkeys(word for row in group for word in row["keywords"]))
    intensity = round(sum(row["emotion_rate"] for row in group) / len(group))
    return {
        "date": group[0]["date"],
        "dates": [row["date"] for row in group],
        "emotion": " / ".join(emotions) or "분석된 감정 없음",
        "emotion_intensity": min(5, max(1, intensity)),
        "keywords": keywords,
    }


def analyze_weekly_diaries(entries: list[dict]) -> WeeklyComicAnalysis:
    """허용된 입력은 날짜, 감정, 감정 강도, 키워드뿐이다."""
    normalized = _normalize_entries(entries)
    groups = _four_chronological_groups(normalized)
    sources = [_group_source(group) for group in groups]
    if settings.use_mock_llm:
        return _mock_analysis(sources)

    # 제목, 일기 원문, 일별 요약 등 허용되지 않은 데이터는 구성하지 않는다.
    input_text = json.dumps(
        [
            {
                "panel_number": index,
                "dates_in_order": source["dates"],
                "emotion": source["emotion"],
                "emotion_intensity": source["emotion_intensity"],
                "keywords": source["keywords"],
            }
            for index, source in enumerate(sources, start=1)
        ],
        ensure_ascii=False,
        separators=(",", ":"),
    )
    try:
        token_count = gpt_num_tokens(input_text, model.basic)
    except Exception:
        token_count = math.ceil(len(input_text.encode("utf-8")) / 2)
        logger.warning("weekly_analysis_token_estimate_fallback input_bytes=%s", len(input_text.encode("utf-8")))
    if token_count > MAX_WEEKLY_INPUT_TOKENS:
        raise WeeklyComicAnalysisError("주간 감정·키워드 입력이 분석 가능한 길이를 넘었습니다.")

    try:
        response = client.responses.parse(
            model=model.advanced,
            instructions=(
                "Create exactly four chronological scene-plan records from the supplied JSON. "
                "The only factual inputs are the dates, analyzed emotions, emotion intensity, and keywords. "
                "Do not use or invent diary events, actions, people, places, objects, or circumstances beyond those keywords. "
                "Use one stable, fictional neutral diary-author avatar across all four panels; do not assign gender, age, or fixed appearance. "
                "Other characters and locations may appear only when directly named in that panel's keywords. "
                "If evidence is sparse, create a simple symbolic still composition using only listed keywords and the emotion. "
                "Do not turn an emotion into a new event. Do not add decorative props. "
                "Each panel must retain the supplied panel number, first date, emotion, intensity, and keywords. "
                "Write action as a concise visual arrangement of listed keyword concepts, not a new narrative action. "
                "Write mood as the supplied emotion expressed subtly at its supplied intensity. "
                "Use one shared protagonist description for the week. The summary may describe only the emotional progression implied by these inputs."
            ),
            input=input_text,
            text_format=WeeklyComicAnalysis,
        )
    except Exception as error:
        raise WeeklyComicAnalysisError("주간 감정·키워드 장면 구성에 실패했습니다.") from error

    if response.output_parsed is None:
        raise WeeklyComicAnalysisError("주간 장면 구성 결과를 읽지 못했습니다.")
    try:
        analysis = WeeklyComicAnalysis.model_validate(response.output_parsed)
    except ValidationError as error:
        raise WeeklyComicAnalysisError("주간 장면 JSON 형식이 올바르지 않습니다.") from error
    return _validate_and_ground_analysis(analysis, sources)


def _validate_and_ground_analysis(
    analysis: WeeklyComicAnalysis,
    sources: list[dict],
) -> WeeklyComicAnalysis:
    """LLM 결과의 날짜와 분석 필드를 원본 분석값에 맞춰 고정한다."""
    panels = []
    for index, (panel, source) in enumerate(zip(analysis.panels, sources, strict=True), start=1):
        keyword_set = set(source["keywords"])
        characters = ["diary_author_avatar"]
        characters.extend(
            character for character in panel.characters
            if character in keyword_set and character not in characters
        )
        location = panel.location if panel.location in keyword_set else "unspecified"
        keywords_text = ", ".join(source["keywords"])
        safe_action = (
            f"Symbolically depict only these analyzed keywords: {keywords_text}."
            if keywords_text
            else "Use a minimal abstract composition with no identifiable props or setting."
        )
        panels.append(WeeklyComicAnalysisPanel(
            panel_number=index,
            event_date=date.fromisoformat(source["date"]),
            emotion=source["emotion"],
            emotion_intensity=source["emotion_intensity"],
            keywords=source["keywords"],
            characters=characters,
            location=location,
            action=safe_action,
            mood=f"{source['emotion']} at intensity {source['emotion_intensity']}/5",
        ))

    # Keep free-form LLM prose out of the persisted summary and image prompt too.
    # Both are derived from the approved analysis fields, not new narrative facts.
    protagonist = "A simple neutral diary-author avatar, visually identical in every panel; no defining physical traits."
    summary = " / ".join(
        f"{source['emotion']} · {', '.join(source['keywords']) or '키워드 없음'}"
        for source in sources
    )[:300]
    return WeeklyComicAnalysis(summary=summary, panels=panels, protagonist_description=protagonist)


def _mock_analysis(sources: list[dict]) -> WeeklyComicAnalysis:
    panels = []
    for index, source in enumerate(sources, start=1):
        keywords_text = ", ".join(source["keywords"])
        action = (
            f"Symbolically depict only these analyzed keywords: {keywords_text}."
            if keywords_text
            else "Use a minimal abstract composition with no identifiable props or setting."
        )
        panels.append(WeeklyComicAnalysisPanel(
            panel_number=index,
            event_date=date.fromisoformat(source["date"]),
            emotion=source["emotion"],
            emotion_intensity=source["emotion_intensity"],
            keywords=source["keywords"],
            characters=["diary_author_avatar"],
            location="unspecified",
            action=action,
            mood=f"{source['emotion']} at intensity {source['emotion_intensity']}/5",
        ))
    return WeeklyComicAnalysis(
        summary=" / ".join(f"{source['emotion']} · {', '.join(source['keywords'])}" for source in sources)[:300],
        panels=panels,
        protagonist_description="A simple neutral diary-author avatar, visually identical in every panel; no defining physical traits.",
    )
