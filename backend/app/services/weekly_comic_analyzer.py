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
    emotion_rate: int = Field(default=3, ge=1, le=10)


class _EnglishWeeklySources(BaseModel):
    entries: list[_EnglishDiarySummary]
    theme_name: str = Field(default="", max_length=120)
    theme_style: str = Field(default="", max_length=1200)


class _TranslationFidelity(BaseModel):
    facts_preserved: bool
    names_and_relationships_preserved: bool
    negation_and_time_preserved: bool
    emotions_and_keywords_preserved: bool
    theme_name_preserved: bool
    theme_style_preserved: bool
    unsupported_facts: bool
    issues: list[str] = Field(default_factory=list, max_length=8)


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
    """장면 후보를 날짜순으로 정리하고, 부족한 수만큼 기록된 일기만 재사용한다."""
    if not entries:
        raise WeeklyComicAnalysisError("분석할 주간 일기 요약이 없습니다.")
    if len(entries) < 4:
        return [[entries[index * len(entries) // 4]] for index in range(4)]
    return [[entry] for entry in entries]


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

    fidelity_input = json.dumps(
        {
            "diaries": [
                {
                    "date": original["date"],
                    "source_korean": original["ai_summary"],
                    "translation_english": translated_entry.summary,
                    "emotion_source": original["emotion"],
                    "emotion_translation": translated_entry.emotion,
                    "keywords_source": original["keywords"],
                    "keywords_translation": translated_entry.keywords,
                }
                for original, translated_entry in zip(source_entries, translated.entries, strict=True)
            ],
            "selected_theme_source": {
                "name": theme_name.strip(),
                "style": theme_style.strip(),
            },
            "selected_theme_translation": {
                "name": translated.theme_name,
                "style": translated.theme_style,
            },
        },
        ensure_ascii=False,
        separators=(",", ":"),
    )
    try:
        fidelity_token_count = gpt_num_tokens(fidelity_input, model.basic)
    except Exception:
        fidelity_token_count = math.ceil(len(fidelity_input.encode("utf-8")) / 2)
    if fidelity_token_count > MAX_WEEKLY_INPUT_TOKENS:
        raise WeeklyComicAnalysisError("번역 사실 검증 입력이 처리 가능한 길이를 넘었습니다.")
    try:
        fidelity_response = client.responses.parse(
            model=model.advanced,
            instructions=(
                "Compare each English translation with its Korean source. Check exact event facts, named people, "
                "relationships, actions, objects, food, places, causes, negation, and time/order. "
                "Also verify each emotion and keyword keeps its meaning and remains linked to the same date. "
                "Verify the translated theme name and visual style preserve the selected source theme, especially its medium, material, "
                "line treatment, texture, and palette; do not replace it with another style. "
                "A concise paraphrase that omits a fact is not faithful. Do not infer missing meaning. "
                "Set unsupported_facts=true for any added or changed fact. Return concise issues."
            ),
            input=fidelity_input,
            text_format=_TranslationFidelity,
        )
    except Exception as error:
        raise WeeklyComicAnalysisError("영어 번역의 사실관계를 검증하지 못했습니다.") from error
    fidelity = fidelity_response.output_parsed
    if fidelity is None:
        raise WeeklyComicAnalysisError("영어 번역 사실 검증 결과를 읽지 못했습니다.")
    try:
        fidelity = _TranslationFidelity.model_validate(fidelity)
    except ValidationError as error:
        raise WeeklyComicAnalysisError("영어 번역 사실 검증 결과 형식이 올바르지 않습니다.") from error
    if not (
        fidelity.facts_preserved
        and fidelity.names_and_relationships_preserved
        and fidelity.negation_and_time_preserved
        and fidelity.emotions_and_keywords_preserved
        and fidelity.theme_name_preserved
        and fidelity.theme_style_preserved
        and not fidelity.unsupported_facts
    ):
        raise WeeklyComicAnalysisError("영어 번역에서 일기 사실이 누락되거나 변경되어 분석을 중단했습니다.")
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
        return _validate_and_ground_analysis(
            _mock_analysis(sources),
            sources,
            user_gender=(user_profile or {}).get("gender"),
        )

    # 날짜별 요약은 사건의 근거, 감정·키워드는 시각화 단서로 전달한다.
    input_text = json.dumps(
        {
            "diary_summaries": [
                {
                    "date": source["date"],
                    "diary_summaries": source["diary_summaries"],
                }
                for source in sources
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
    "Create exactly four chronological comic panels from the supplied English diary summaries.\n"
    "- Diary summaries alone define every fact: people, relationships, actions, objects, food, places, events, causes and time. Never invent, replace or infer facts.\n"
    "- Each panel uses exactly one supplied diary date; return that exact date. Never merge dates.\n"
    "- With four or more diary dates, choose four distinct dates and rank meaningful documented events. With fewer dates, reuse dates as needed.\n"
    "- For a reused date, depict only the same recorded event with a different camera framing; do not imply a new action, moment or setting.\n"
    "- Use emotion, intensity and keywords only for visual expression; copy them from the selected diary. They cannot establish facts.\n"
    "- For each panel, write a distinct, concise Korean display_summary describing that panel's actual event; do not use a generic repeated sentence. Keep the weekly summary grounded too.\n"
    "- Keep image actions concise English. Return protagonist description in concise English.\n"
    "- If the diary author appears, use the supplied gender consistently in all panels; if absent, keep the author gender-neutral. Never guess missing profile details.\n"
    "- Keep documented recurring people consistent; do not invent appearance traits.\n"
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
    return _validate_and_ground_analysis(
        analysis,
        sources,
        user_gender=(user_profile or {}).get("gender"),
    )


def _validate_and_ground_analysis(
    analysis: WeeklyComicAnalysis,
    sources: list[dict],
    user_gender: str | None = None,
) -> WeeklyComicAnalysis:
    """날짜를 정확히 대조하고, 장면 사실과 분석 보조값을 원본 일기에서 고정한다."""
    entries_by_date = {
        entry["date"]: entry
        for source in sources
        for entry in source["diary_summaries"]
    }
    if len(analysis.panels) != 4:
        raise WeeklyComicAnalysisError("주간 장면은 정확히 네 컷이어야 합니다.")
    panels = []
    panel_dates = [panel.event_date.isoformat() for panel in analysis.panels]
    if panel_dates != sorted(panel_dates):
        raise WeeklyComicAnalysisError("주간 장면 날짜가 오름차순이 아닙니다.")
    if len(entries_by_date) >= 4 and len(set(panel_dates)) != 4:
        raise WeeklyComicAnalysisError("일기가 네 개 이상이면 네 날짜의 장면을 각각 선택해야 합니다.")

    for index, panel in enumerate(analysis.panels, start=1):
        source_entry = entries_by_date.get(panel.event_date.isoformat())
        if source_entry is None:
            raise WeeklyComicAnalysisError("장면 날짜가 원본 DB 일기 날짜와 일치하지 않습니다.")
        source_summary = source_entry["summary"].strip()
        if not source_summary:
            raise WeeklyComicAnalysisError("선택된 날짜의 원본 일기 요약이 비어 있습니다.")
        # The image prompt's action field is the source fact itself, never the model's invented paraphrase.
        safe_action = source_summary
        if len(safe_action) > 220:
            raise WeeklyComicAnalysisError(
                "원본 일기 요약이 장면 필드 제한보다 길어 핵심 내용을 자르지 않고는 안전하게 전달할 수 없습니다."
            )
        characters = [
            character[:80] for character in panel.characters
            if character.strip()
            and character.casefold() in source_summary.casefold()
        ][:8]
        emotion = source_entry.get("emotion") or "Not specified"
        try:
            emotion_rate = min(10, max(1, int(source_entry.get("emotion_rate", 3))))
        except (TypeError, ValueError):
            emotion_rate = 3
        keywords = [value[:40] for value in source_entry.get("keywords", []) if value][:8]
        display_summary = panel.display_summary.strip()
        if not display_summary:
            display_summary = source_summary[:180]
        location = panel.location.strip()
        if not location or location.casefold() == "unspecified" or location.casefold() not in source_summary.casefold():
            location = "unspecified"
        panels.append(WeeklyComicAnalysisPanel(
            panel_number=index,
            event_date=panel.event_date,
            emotion=emotion[:60],
            emotion_intensity=emotion_rate,
            keywords=keywords,
            characters=characters,
            location=location[:120],
            action=safe_action[:220],
            mood=f"Visual atmosphere guided only by recorded emotion: {emotion[:80]}",
            display_summary=display_summary[:180],
        ))

    gender = user_gender if user_gender in {"male", "female"} else None
    if gender:
        protagonist = f"If shown, diary author is {gender}-presenting in every panel; no stereotypes or unsupported traits."
    else:
        protagonist = "If shown, diary author is gender-neutral in every panel; do not assign gender or add an unrecorded person."
    summary = analysis.summary.strip()[:300] or "이번 주 일기에 기록된 장면을 담았어요."
    return WeeklyComicAnalysis(summary=summary, panels=panels, protagonist_description=protagonist)


def _mock_analysis(sources: list[dict]) -> WeeklyComicAnalysis:
    if not sources:
        raise WeeklyComicAnalysisError("분석할 주간 일기 요약이 없습니다.")
    selected_sources = sources[:4] if len(sources) >= 4 else [sources[index * len(sources) // 4] for index in range(4)]
    panels = []
    for index, source in enumerate(selected_sources, start=1):
        source_summary = " ".join(
            entry["summary"] for entry in source["diary_summaries"]
        ).strip()
        if len(source_summary) > 220:
            raise WeeklyComicAnalysisError(
                "원본 일기 요약이 장면 필드 제한보다 길어 핵심 내용을 자르지 않고는 안전하게 전달할 수 없습니다."
            )
        lead_entry = source["diary_summaries"][0] if source["diary_summaries"] else {}
        action = source_summary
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
            display_summary=source_summary[:180] or "기록된 장면",
        ))
    return WeeklyComicAnalysis(
        summary="이번 주 일기 요약을 바탕으로 네 장면을 구성했어요.",
        panels=panels,
        protagonist_description="Show only people confirmed by the diary summaries; do not invent appearances.",
    )


def ground_weekly_analysis(
    analysis: WeeklyComicAnalysis,
    entries: list[dict],
    user_gender: str | None = None,
) -> WeeklyComicAnalysis:
    """다시 조회한 DB 요약에 분석 결과를 맞추고 날짜·사실·보조값을 정규화한다."""
    normalized = _normalize_entries(entries)
    groups = _four_chronological_groups(normalized)
    return _validate_and_ground_analysis(
        analysis,
        [_group_source(group) for group in groups],
        user_gender=user_gender,
    )
