"""DB 분석값을 영어로 변환하고 이해 가능한 일기로 네 장면을 구성한다."""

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
    summary: str = Field(default="", max_length=1500)
    emotion: str = Field(default="", max_length=80)
    emotion_rate: int = Field(default=3, ge=1, le=5)
    keywords: list[str] = Field(default_factory=list)
    understandable: bool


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

        raw_keywords = item.get("keywords") or []
        if isinstance(raw_keywords, str):
            raw_keywords = [raw_keywords]
        try:
            emotion_rate = int(item.get("emotion_rate", 3))
        except (TypeError, ValueError):
            emotion_rate = 3
        if not 1 <= emotion_rate <= 5:
            emotion_rate = 3
        normalized.append({
            "date": event_date.isoformat(),
            "ai_summary": str(item.get("ai_summary") or "").strip(),
            "emotion": str(item.get("emotion") or "").strip(),
            "emotion_rate": emotion_rate,
            "keywords": [
                str(word).strip() for word in raw_keywords
                if str(word).strip()
            ],
            "understandable": bool(item.get("understandable", False)),
        })
    normalized.sort(key=lambda item: item["date"])
    return normalized


def translate_weekly_sources(
    entries: list[dict], theme_name: str, theme_style: str,
) -> tuple[list[dict], str, str]:
    """DB 일기 요약과 선택 테마를 사실을 보태지 않고 영어로 옮긴다."""
    normalized = _normalize_entries(entries)
    source_entries = [row for row in normalized if row["ai_summary"] or row["keywords"]]
    if not source_entries:
        raise WeeklyComicAnalysisError(
            "diaries_ai_analysis.analyzed_data.ai_summaries에 주간 요약이 없습니다."
        )
    request_data = {
        "entries": [
            {
                "date": row["date"],
                "summary": row["ai_summary"],
                "emotion": row["emotion"],
                "emotion_rate": row["emotion_rate"],
                "keywords": row["keywords"],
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
                "Translate each diary summary, emotion, keyword, and theme field into concise English. "
                "Preserve each diary's date and keep its emotion and keywords attached to that same date. "
                "Translate emotion and keywords faithfully; do not infer a different emotion or add facts. "
                "If an input summary, emotion, or keyword list is empty, keep that field empty; never fill missing data from context. "
                "Set understandable=true only when the supplied summary and keywords identify a concrete event, action, or situation. "
                "Set it false when the diary is unintelligible or has no identifiable event; emotion alone is not enough. "
                "This is translation and comprehension classification only: do not add, explain, or invent details. "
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
    english_text.extend(row.emotion for row in translated.entries)
    english_text.extend(word for row in translated.entries for word in row.keywords)
    english_text.extend((translated.theme_name, translated.theme_style))
    if any(re.search(r"[\uac00-\ud7a3]", value) for value in english_text):
        raise WeeklyComicAnalysisError("영어 주간 요약 또는 테마에 한국어가 남아 있습니다.")
    return (
        [
            {
                "date": row.date,
                "ai_summary": row.summary,
                "emotion": row.emotion if source["emotion"] else "",
                # Intensity is numeric analysis data, so preserve the exact DB value.
                "emotion_rate": source["emotion_rate"],
                "keywords": row.keywords if source["keywords"] else [],
                "understandable": row.understandable,
            }
            for source, row in zip(source_entries, translated.entries, strict=True)
        ],
        translated.theme_name,
        translated.theme_style,
    )


def analyze_weekly_diaries(
    entries: list[dict], user_profile: dict | None = None,
) -> WeeklyComicAnalysis:
    """이해 가능한 일기 요약·감정·키워드로 네 장면을 구성한다."""
    normalized = _normalize_entries(entries)
    sources = [row for row in normalized if row.get("understandable")]
    if not sources:
        raise WeeklyComicAnalysisError(
            "내용을 이해할 수 있는 주간 일기가 없어 만화 장면을 구성하지 못했습니다."
        )
    if settings.use_mock_llm:
        return _mock_analysis(sources, user_profile or {})

    input_text = json.dumps(
        {
            "user_profile": user_profile or {},
            "diaries": sources,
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
        raise WeeklyComicAnalysisError("이해 가능한 주간 일기 분석 입력이 너무 깁니다.")

    try:
        response = client.responses.parse(
            model=model.advanced,
instructions=(
    "Analyze only the supplied entries marked understandable and generate exactly four distinct scene plans.\n"
    "- Diary summaries are the source of events; use each date's DB emotion and keywords as linked analysis data.\n"
    "- Select documented moments in chronological order. Use each panel's event_date from its source diary date.\n"
    "- Never invent or infer events, actions, people, places, props, relationships, or emotional causes.\n"
    "- If there are fewer than four distinct events, use distinct visual focuses within documented events without implying repeated or new events. Never duplicate an identical scene.\n"
    "- Convey the supplied emotion naturally through facial expression, posture, gesture, color, and atmosphere; do not exaggerate it.\n"
    "- Include only people supported by the summary or keywords. Keep recurring people consistent. Follow supplied user gender/age only; never guess missing values.\n"
    "- Write action and protagonist_description in concise English. Keep the final image prompt entirely in English.\n"
    "- Make each person full-body and fully inside the panel with safe margins.\n"
    "- Use one 10:7 landscape page, four equal 2x2 panels in chronological order, with clear borders and a consistent crayon texture.\n"
    "- The image must contain no letters, writing, numbers, fake glyphs, signs, labels, captions, logos, watermarks, signatures, or speech/thought bubbles. Use visual cues only.\n"
    "- Write the saved summary as a short, friendly Korean comment based only on the supplied diary facts."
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
    return _validate_and_ground_analysis(analysis, sources, user_profile or {})


def _validate_and_ground_analysis(
    analysis: WeeklyComicAnalysis,
    sources: list[dict],
    user_profile: dict | None = None,
) -> WeeklyComicAnalysis:
    """LLM 결과의 날짜·감정·키워드를 실제 DB 분석 행에 다시 고정한다."""
    panels = []
    sources_by_date = {source["date"]: source for source in sources}
    ordered_panels = sorted(analysis.panels, key=lambda panel: panel.event_date)
    for index, panel in enumerate(ordered_panels, start=1):
        source = sources_by_date.get(panel.event_date.isoformat())
        if source is None:
            source = sources[min(index - 1, len(sources) - 1)]
        source_summary = source["ai_summary"]
        action = panel.action.strip()
        safe_action = action if action and not re.search(r"[\uac00-\ud7a3]", action) else (
            f"Depict only these documented details: {source_summary or ', '.join(source['keywords'])}. "
            f"Show {source['emotion']} through facial expression, posture, and color."
        )
        characters = [
            character for character in panel.characters
            if character.casefold() in source_summary.casefold()
            or any(character.casefold() in word.casefold() for word in source["keywords"])
        ]
        source_keywords = source["keywords"]
        selected_keywords = [
            keyword for keyword in panel.keywords
            if any(keyword.casefold() == source_keyword.casefold() for source_keyword in source_keywords)
        ]
        if not selected_keywords:
            selected_keywords = source_keywords[:3]
        panels.append(WeeklyComicAnalysisPanel(
            panel_number=index,
            event_date=date.fromisoformat(source["date"]),
            emotion=source["emotion"] or "Not specified",
            emotion_intensity=source["emotion_rate"],
            keywords=selected_keywords,
            characters=characters,
            location="unspecified",
            action=safe_action[:220],
            mood=f"Show {source['emotion'] or 'the documented emotion'} naturally, without adding an event"[:120],
        ))

    profile_parts = []
    if user_profile.get("gender"):
        profile_parts.append(f"gender {user_profile['gender']}")
    else:
        profile_parts.append("gender unspecified; do not guess")
    if user_profile.get("age") is not None:
        profile_parts.append(f"age {user_profile['age']}")
    else:
        profile_parts.append("age unspecified; do not guess")
    protagonist = "Diary author: " + ", ".join(profile_parts) + ". Do not invent other appearance details."
    summary = analysis.summary.strip()[:300]
    if not summary:
        summary = "이번 주 일기 요약을 바탕으로 네 장면을 구성했어요."
    return WeeklyComicAnalysis(summary=summary, panels=panels, protagonist_description=protagonist)


def _mock_analysis(sources: list[dict], user_profile: dict) -> WeeklyComicAnalysis:
    panels = []
    for index in range(4):
        source = sources[min(index, len(sources) - 1)]
        source_summary = source["ai_summary"]
        action = (
            f"Panel {index + 1} uses a distinct visual focus on this documented moment: "
            f"{source_summary}. Show {source['emotion']} naturally; add no event."
        )
        panels.append(WeeklyComicAnalysisPanel(
            panel_number=index + 1,
            event_date=date.fromisoformat(source["date"]),
            emotion=source["emotion"] or "Not specified",
            emotion_intensity=source["emotion_rate"],
            keywords=source["keywords"],
            characters=[],
            location="unspecified",
            action=action[:220],
            mood=f"Show {source['emotion'] or 'the documented emotion'} naturally",
        ))
    return WeeklyComicAnalysis(
        summary="이번 주 일기 요약을 바탕으로 네 장면을 구성했어요.",
        panels=panels,
        protagonist_description=(
            f"Use the supplied gender {user_profile.get('gender')} and age {user_profile.get('age')}; "
            "do not guess missing profile details."
        ),
    )
