"""DB에 저장된 일기 요약을 번역하고 4컷 장면 JSON을 구성한다."""

import json
import logging
import math
import re
from datetime import date

from pydantic import BaseModel, Field, ValidationError

from backend.app.core.common import client, gpt_num_tokens, model
from backend.app.core.config import settings
from backend.app.schemas.weekly_comics import WeeklyComicAnalysis, WeeklyComicAnalysisPanel

MAX_WEEKLY_INPUT_TOKENS = 16_000
logger = logging.getLogger(__name__)


class WeeklyComicAnalysisError(ValueError):
    """주간 일기 요약 분석 결과를 안전하게 만들지 못했다."""


class _EnglishDiarySummary(BaseModel):
    date: str
    summary: str = Field(min_length=1, max_length=1500)


class _EnglishWeeklySources(BaseModel):
    entries: list[_EnglishDiarySummary]
    theme_name: str = Field(min_length=1, max_length=120)
    theme_style: str = Field(min_length=1, max_length=1200)


def _normalize_entries(entries: list[dict]) -> list[dict]:
    normalized = []
    for item in entries:
        event_date = item.get("date")
        if not isinstance(event_date, date):
            try:
                event_date = date.fromisoformat(str(event_date))
            except ValueError as error:
                raise WeeklyComicAnalysisError("주간 분석 날짜 형식이 올바르지 않습니다.") from error

        normalized.append({
            "date": event_date.isoformat(),
            "ai_summary": str(item.get("ai_summary") or "").strip(),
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
    return {
        "date": group[0]["date"],
        "dates": [row["date"] for row in group],
        "diary_summaries": [
            {"date": row["date"], "summary": row["ai_summary"]}
            for row in group if row["ai_summary"]
        ],
    }


def translate_weekly_sources(
    entries: list[dict], theme_name: str, theme_style: str,
) -> tuple[list[dict], str, str]:
    """DB 일기 요약과 선택 테마를 사실을 보태지 않고 영어로 옮긴다."""
    normalized = _normalize_entries(entries)
    source_entries = [row for row in normalized if row["ai_summary"]]
    if not source_entries:
        raise WeeklyComicAnalysisError(
            "diaries_ai_analysis.analyzed_data.ai_summaries에 주간 요약이 없습니다."
        )
    request_data = {
        "entries": [
            {"date": row["date"], "summary": row["ai_summary"]}
            for row in source_entries
        ],
        "theme_name": theme_name.strip(),
        "theme_style": theme_style.strip(),
    }
    input_text = json.dumps(request_data, ensure_ascii=False, separators=(",", ":"))
    try:
        token_count = gpt_num_tokens(input_text, model.basic)
    except Exception:
        token_count = math.ceil(len(input_text.encode("utf-8")) / 2)
        logger.warning("weekly_translation_token_estimate_fallback input_bytes=%s", len(input_text.encode("utf-8")))
    if token_count > MAX_WEEKLY_INPUT_TOKENS:
        raise WeeklyComicAnalysisError("주간 요약 입력이 영어 번역 가능한 길이를 넘었습니다.")

    try:
        response = client.responses.parse(
            model=model.advanced,
            instructions=(
                "Translate every supplied Korean diary summary and theme field into concise, natural English. "
                "This is translation only: preserve names, actions, objects, places, and meaning exactly; "
                "do not infer, explain, omit, or add any fact. Keep each date unchanged. "
                "Return all text fields in English, including romanized Korean names when needed."
            ),
            input=input_text,
            text_format=_EnglishWeeklySources,
        )
    except Exception as error:
        raise WeeklyComicAnalysisError("주간 요약을 영어로 변환하지 못했습니다.") from error
    translated = response.output_parsed
    if translated is None:
        raise WeeklyComicAnalysisError("영어 주간 요약 결과를 읽지 못했습니다.")
    try:
        translated = _EnglishWeeklySources.model_validate(translated)
    except ValidationError as error:
        raise WeeklyComicAnalysisError("영어 주간 요약 형식이 올바르지 않습니다.") from error

    expected_dates = [row["date"] for row in source_entries]
    translated_dates = [row.date for row in translated.entries]
    if translated_dates != expected_dates:
        raise WeeklyComicAnalysisError("영어 주간 요약의 날짜가 원본 일기와 일치하지 않습니다.")
    english_text = [row.summary for row in translated.entries]
    english_text.extend((translated.theme_name, translated.theme_style))
    if any(re.search(r"[\uac00-\ud7a3]", value) for value in english_text):
        raise WeeklyComicAnalysisError("영어 주간 요약 또는 테마에 한국어가 남아 있습니다.")
    return (
        [
            {"date": row.date, "ai_summary": row.summary}
            for row in translated.entries
        ],
        translated.theme_name,
        translated.theme_style,
    )


def analyze_weekly_diaries(entries: list[dict]) -> WeeklyComicAnalysis:
    """영어로 변환된 DB 일기 요약만으로 네 장면을 구성한다."""
    normalized = _normalize_entries(entries)
    groups = _four_chronological_groups(normalized)
    sources = [_group_source(group) for group in groups]
    if settings.use_mock_llm:
        return _mock_analysis(sources)

    # DB에 저장된 일기 요약만 장면의 사실 근거로 전달한다.
    input_text = json.dumps(
        [
            {
                "panel_number": index,
                "dates_in_order": source["dates"],
                "diary_summaries": source["diary_summaries"],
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
        raise WeeklyComicAnalysisError("영어 주간 요약 입력이 장면 분석 가능한 길이를 넘었습니다.")

    try:
        response = client.responses.parse(
            model=model.advanced,
instructions=(
    "Analyze the supplied English diary summaries and generate exactly four scene plans.\r\n"
    "- Use the summaries as the sole source of facts; never invent or infer events, actions, people, places, props, relationships, or causes.\r\n"
    "- Select the most meaningful documented moments, preserve their meaning, and keep their chronological order.\r\n"
    "- When a summary is sparse, depict only its confirmed details. Reuse a documented moment if needed; do not create extra story beats.\r\n"
    "- Keep people and objects limited to details explicitly stated or necessarily implied by the summary. Do not assign unstated appearances.\r\n"
    "- Write every scene action and protagonist description in concise English.\r\n"
    "- Keep recurring people visually consistent; the protagonist need not appear in every panel.\r\n"
    "- Create one 10:7 landscape page with four equal panels in a clear 2x2 chronological layout.\r\n"
    "- Do not put text, dates, numbers, logos, watermarks, speech bubbles, or thought bubbles in the image.\r\n"
    "- Write summary as a short, friendly Korean comment based only on documented events."
),
            input=input_text,
            text_format=WeeklyComicAnalysis,
        )
    except Exception as error:
        raise WeeklyComicAnalysisError("영어 요약 기반 주간 장면 구성에 실패했습니다.") from error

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
    """LLM 결과의 날짜를 고정하고 장면을 번역된 일기 요약에 한정한다."""
    panels = []
    for index, (panel, source) in enumerate(zip(analysis.panels, sources, strict=True), start=1):
        source_summary = " ".join(
            entry["summary"] for entry in source["diary_summaries"]
        ).strip()
        action = panel.action.strip()
        safe_action = action if action and not re.search(r"[\uac00-\ud7a3]", action) else (
            f"Depict only this documented diary event: {source_summary}. Add no other event."
        )
        characters = [
            character for character in panel.characters
            if character.casefold() in source_summary.casefold()
        ]
        panels.append(WeeklyComicAnalysisPanel(
            panel_number=index,
            event_date=date.fromisoformat(source["date"]),
            emotion="Not specified",
            emotion_intensity=3,
            keywords=[],
            characters=characters,
            location="unspecified",
            action=safe_action[:220],
            mood="Follow only the documented diary event",
        ))

    protagonist = "Show only people confirmed by the diary summaries; do not invent appearances."
    summary = analysis.summary.strip()[:300]
    if not summary:
        summary = "이번 주 일기 요약을 바탕으로 네 장면을 구성했어요."
    return WeeklyComicAnalysis(summary=summary, panels=panels, protagonist_description=protagonist)


def _mock_analysis(sources: list[dict]) -> WeeklyComicAnalysis:
    panels = []
    for index, source in enumerate(sources, start=1):
        source_summary = " ".join(
            entry["summary"] for entry in source["diary_summaries"]
        ).strip()
        action = f"Depict only this documented diary event: {source_summary}. Add no other event."
        panels.append(WeeklyComicAnalysisPanel(
            panel_number=index,
            event_date=date.fromisoformat(source["date"]),
            emotion="Not specified",
            emotion_intensity=3,
            keywords=[],
            characters=[],
            location="unspecified",
            action=action[:220],
            mood="Follow only the documented diary event",
        ))
    return WeeklyComicAnalysis(
        summary="이번 주 일기 요약을 바탕으로 네 장면을 구성했어요.",
        panels=panels,
        protagonist_description="Show only people confirmed by the diary summaries; do not invent appearances.",
    )
