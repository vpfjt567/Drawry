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
    emotion: str = Field(default="Not specified", max_length=120)
    keywords: list[str] = Field(default_factory=list, max_length=20)
    emotion_rate: int = Field(default=3, ge=1, le=5)


class _EnglishWeeklySources(BaseModel):
    entries: list[_EnglishDiarySummary]
    theme_name: str = Field(default="", max_length=120)
    theme_style: str = Field(default="", max_length=1200)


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
            "emotion": str(item.get("emotion") or "Not specified").strip(),
            "keywords": [str(value).strip()[:80] for value in (item.get("keywords") or []) if str(value).strip()][:20],
            "emotion_rate": int(item.get("emotion_rate") or 3),
        })
    normalized.sort(key=lambda item: item["date"])
    return normalized


def _four_chronological_groups(entries: list[dict]) -> list[list[dict]]:
    """주 전체를 날짜순으로 네 컷에 나눈다. 일기 수가 적으면 해당 일기를 반복 배정한다."""
    if not entries:
        raise WeeklyComicAnalysisError("분석할 주간 일기 요약이 없습니다.")
    if len(entries) < 4:
        return [[entries[index * len(entries) // 4]] for index in range(4)]
    return [
        entries[index * len(entries) // 4:(index + 1) * len(entries) // 4]
        for index in range(4)
    ]


def _group_source(group: list[dict]) -> dict:
    return {
        "date": group[0]["date"],
        "dates": [row["date"] for row in group],
        "diary_summaries": [
            {
                "date": row["date"],
                "summary": row["ai_summary"],
                "emotion": row["emotion"],
                "keywords": row["keywords"],
                "emotion_rate": row["emotion_rate"],
            }
            for row in group if row["ai_summary"]
        ],
    }


def translate_weekly_sources(
    entries: list[dict], theme_name: str = "", theme_style: str = "",
) -> tuple[list[dict], str, str]:
    """DB 일기 요약과 선택 테마를 사실을 보태지 않고 영어로 옮긴다."""
    normalized = _normalize_entries(entries)
    source_entries = [row for row in normalized if row["ai_summary"]]
    if not source_entries and not (theme_name.strip() or theme_style.strip()):
        raise WeeklyComicAnalysisError(
            "diaries_ai_analysis.analyzed_data.ai_summaries에 주간 요약이 없습니다."
        )
    request_data = {
        "entries": [
            {
                "date": row["date"], "summary": row["ai_summary"],
                "emotion": row["emotion"], "keywords": row["keywords"],
                "emotion_rate": row["emotion_rate"],
            }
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
                "Translate every supplied Korean diary summary, emotion, keyword, and theme field into concise, natural English. "
                "This is translation only: preserve names, actions, objects, places, and meaning exactly; "
                "do not infer, explain, omit, or add any fact. Keep dates and emotion_rate unchanged. "
                "Keep keyword count and order unchanged. "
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
    for original, translated_entry in zip(source_entries, translated.entries, strict=True):
        if translated_entry.emotion_rate != original["emotion_rate"]:
            raise WeeklyComicAnalysisError("영어 번역 중 감정 강도가 변경되었습니다.")
        if len(translated_entry.keywords) != len(original["keywords"]):
            raise WeeklyComicAnalysisError("영어 번역 중 일기 키워드 수가 변경되었습니다.")
    english_text = [row.summary for row in translated.entries]
    english_text.extend(row.emotion for row in translated.entries)
    english_text.extend(keyword for row in translated.entries for keyword in row.keywords)
    english_text.extend((translated.theme_name, translated.theme_style))
    if any(re.search(r"[\uac00-\ud7a3]", value) for value in english_text):
        raise WeeklyComicAnalysisError("영어 주간 요약 또는 테마에 한국어가 남아 있습니다.")
    return (
        [
            {
                "date": row.date, "ai_summary": row.summary, "emotion": row.emotion,
                "keywords": row.keywords, "emotion_rate": row.emotion_rate,
            }
            for row in translated.entries
        ],
        translated.theme_name,
        translated.theme_style,
    )


def analyze_weekly_diaries(entries: list[dict], user_profile: dict | None = None) -> WeeklyComicAnalysis:
    """영어로 변환된 DB 일기 요약만으로 네 장면을 구성한다."""
    normalized = _normalize_entries(entries)
    groups = _four_chronological_groups(normalized)
    sources = [_group_source(group) for group in groups]
    if settings.use_mock_llm:
        return _mock_analysis(sources)

    # 날짜별 요약은 사건의 근거, 감정·키워드는 시각화 단서로 전달한다.
    input_text = json.dumps(
        {
            "panels": [
                {
                    "panel_number": index,
                    "date": source["date"],
                    "diary_summaries": source["diary_summaries"],
                }
                for index, source in enumerate(sources, start=1)
            ],
            "user_profile": user_profile or {},
        },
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
    "Analyze every supplied English diary summary and create exactly four chronological comic panels.\n"
    "- Diary summaries are the only source of events, people, objects, places, actions, relationships and causes. Never invent facts.\n"
    "- Each panel must depict one diary date only, and event_date must match the date of the source summary depicted. Do not merge dates.\n"
    "- Prefer distinct documented moments. If there are too few, split one diary into separate moments only when its summary supports them.\n"
    "- If one diary has only one event, use that same confirmed event in multiple panels with different framing; add no new action or setting.\n"
    "- Use emotion and keywords only to guide expression and atmosphere, never to add events.\n"
    "- Keep all image scene actions and protagonist description concise English. Return display_summary and weekly summary in natural Korean, strictly grounded in the diaries.\n"
    "- Use supplied gender and age only when present; do not guess missing profile details. Keep recurring people consistent.\n"
    "- One landscape 10:7 page, four equal panels in a 2x2 grid, chronological order. No text, dates, numbers, logos, watermark, or speech/thought bubbles."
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
        matching_diaries = [
            entry for entry in source["diary_summaries"]
            if entry["date"] == panel.event_date.isoformat()
        ]
        if not matching_diaries:
            matching_diaries = source["diary_summaries"][:1]
        event_date = date.fromisoformat(matching_diaries[0]["date"]) if matching_diaries else date.fromisoformat(source["date"])
        source_summary = " ".join(entry["summary"] for entry in matching_diaries).strip()
        action = panel.action.strip()
        safe_action = action if action and not re.search(r"[\uac00-\ud7a3]", action) else (
            f"Depict only this documented diary event: {source_summary}. Add no other event."
        )
        characters = [
            character for character in panel.characters
            if character.casefold() in source_summary.casefold()
        ]
        source_diaries = matching_diaries
        lead_entry = source_diaries[0] if source_diaries else {}
        emotion = lead_entry.get("emotion") or "Not specified"
        try:
            emotion_rate = min(5, max(1, int(lead_entry.get("emotion_rate", 3))))
        except (TypeError, ValueError):
            emotion_rate = 3
        keywords = [value[:40] for value in lead_entry.get("keywords", []) if value][:3]
        display_summary = panel.display_summary.strip()
        if not display_summary or not re.search(r"[\uac00-\ud7a3]", display_summary):
            display_summary = "일기에 기록된 장면을 담았어요."
        panels.append(WeeklyComicAnalysisPanel(
            panel_number=index,
            event_date=event_date,
            emotion=emotion[:60],
            emotion_intensity=emotion_rate,
            keywords=keywords,
            characters=characters,
            location="unspecified",
            action=safe_action[:220],
            mood="Follow only the documented diary event",
            display_summary=display_summary[:180],
        ))

    protagonist = analysis.protagonist_description.strip()
    if not protagonist or re.search(r"[\uac00-\ud7a3]", protagonist):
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
        lead_entry = source["diary_summaries"][0] if source["diary_summaries"] else {}
        action = f"Depict only this documented diary event: {source_summary}. Add no other event."
        panels.append(WeeklyComicAnalysisPanel(
            panel_number=index,
            event_date=date.fromisoformat(source["date"]),
            emotion=lead_entry.get("emotion") or "Not specified",
            emotion_intensity=lead_entry.get("emotion_rate") or 3,
            keywords=lead_entry.get("keywords") or [],
            characters=[],
            location="unspecified",
            action=action[:220],
            mood="Follow only the documented diary event",
            display_summary="일기에 기록된 장면을 담았어요.",
        ))
    return WeeklyComicAnalysis(
        summary="이번 주 일기 요약을 바탕으로 네 장면을 구성했어요.",
        panels=panels,
        protagonist_description="Show only people confirmed by the diary summaries; do not invent appearances.",
    )
