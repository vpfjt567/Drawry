"""DB 일기 원문과 보조 분석을 바탕으로 4컷 장면 JSON을 구성한다."""

import json
import logging
import math
import re
from datetime import date, datetime, timezone

from pydantic import ValidationError

from backend.app.core.common import client, gpt_num_tokens, model
from backend.app.core.config import settings
from backend.app.schemas.weekly_comics import WeeklyComicAnalysis, WeeklyComicAnalysisPanel

MAX_WEEKLY_INPUT_TOKENS = 16_000
logger = logging.getLogger(__name__)
_HANGUL_RE = re.compile(r"[\uac00-\ud7af]")
_TECHNICAL_STORY_RE = re.compile(
    r"\b(?:landscape|panels?|grid|watermarks?|speech|thought bubbles?|comic page|aspect ratio|image prompt|image generation)\b"
    r"|\b\d+\s*[:x×]\s*\d+\b|2\s*[x×]\s*2"
    r"|패널|격자|이미지\s*생성|그림\s*생성|레이아웃|가로형|세로형|화면\s*비율|말풍선|워터마크|만화\s*페이지",
    re.IGNORECASE,
)


class WeeklyComicAnalysisError(ValueError):
    """주간 일기 요약 분석 결과를 안전하게 만들지 못했다."""


def is_weekly_story_summary(value: object) -> bool:
    """Return whether a value looks like user-facing Korean prose rather than image instructions."""
    if not isinstance(value, str):
        return False
    summary = value.strip()
    return bool(summary and _HANGUL_RE.search(summary) and not _TECHNICAL_STORY_RE.search(summary))


def _fallback_weekly_story(entries: list[dict]) -> str:
    summaries = [str(row.get("ai_summary") or "").strip() for row in entries]
    summaries = [
        summary if summary.endswith((".", "。", "!", "！", "?", "？")) else summary + "。"
        for summary in summaries if summary
    ]
    if not summaries:
        return "이번 주 일기 내용을 불러오지 못했어요."
    # Source summaries are already AI-written Korean diary summaries; joining them does not add facts.
    story = "이번 주에는 " + " ".join(summaries)
    return story[:300] if is_weekly_story_summary(story) else "이번 주 일기 내용을 불러오지 못했어요."


def generate_weekly_story_summary(entries: list[dict]) -> str:
    """Summarize Korean diary summaries into the user-facing weekly story field."""
    unique_summaries = []
    seen = set()
    for row in entries:
        summary = str(row.get("ai_summary") or "").strip()
        identity = str(row.get("diary_id") or row.get("date") or summary)
        if summary and identity not in seen:
            seen.add(identity)
            unique_summaries.append({"date": str(row.get("date") or ""), "ai_summary": summary})
    if not unique_summaries:
        return "이번 주 일기 내용을 불러오지 못했어요."
    if settings.use_mock_llm:
        return _fallback_weekly_story(unique_summaries)

    try:
        response = client.responses.create(
            model=model.advanced,
            instructions=(
                "Write a concise, natural Korean paragraph for the user-facing field '이번 주 이야기'. "
                "Synthesize the supplied diary summaries into the week's main experiences and emotional flow. "
                "Use only facts in the summaries; do not invent people, events, places, causes, or emotions. "
                "Do not list summaries mechanically. Never write image prompts, layout rules, aspect ratios, panel/grid instructions, "
                "technical settings, English, or meta commentary. Return only the Korean story, at most 300 characters."
            ),
            input=json.dumps({"diary_summaries": unique_summaries}, ensure_ascii=False, separators=(",", ":")),
        )
        result = str(getattr(response, "output_text", "") or "").strip()
        if is_weekly_story_summary(result):
            return result[:300]
        logger.warning("weekly_story_summary_invalid_output; using source-summary fallback")
    except Exception as error:
        logger.exception(
            "timestamp=%s stage=weekly_story_summary error_type=%s file=weekly_comic_analyzer.py function=generate_weekly_story_summary message=%s",
            datetime.now(timezone.utc).isoformat(), type(error).__name__, error,
        )
    return _fallback_weekly_story(unique_summaries)


def _normalize_entries(entries: list[dict]) -> list[dict]:
    normalized = []
    for item in entries:
        event_date = item.get("date")
        if not isinstance(event_date, date):
            try:
                event_date = date.fromisoformat(str(event_date))
            except ValueError as error:
                raise WeeklyComicAnalysisError("주간 분석 날짜 형식이 올바르지 않습니다.") from error

        raw_rate = item.get("emotion_rate")
        if raw_rate is None:
            raise WeeklyComicAnalysisError("일기의 emotion_rate 값이 없습니다.")
        try:
            emotion_rate = int(raw_rate)
        except (TypeError, ValueError) as error:
            raise WeeklyComicAnalysisError("일기의 emotion_rate 값이 정수가 아닙니다.") from error
        if not 1 <= emotion_rate <= 10:
            raise WeeklyComicAnalysisError("일기의 emotion_rate 값이 허용 범위(1~10)를 벗어났습니다.")

        normalized.append({
            "date": event_date.isoformat(),
            "ai_summary": str(item.get("ai_summary") or "").strip(),
            "diary_text": str(item.get("diary_text") or "").strip(),
            "diary_id": str(item.get("diary_id") or "").strip(),
            "emotion": str(item.get("emotion") or "Not specified").strip(),
            "keywords": [str(value).strip()[:80] for value in (item.get("keywords") or []) if str(value).strip()][:20],
            "emotion_rate": emotion_rate,
        })
    normalized.sort(key=lambda item: item["date"])
    return normalized


def select_weekly_diaries_by_emotion_rate(entries: list[dict], limit: int = 4) -> list[dict]:
    """Select high emotion_rate diary summaries, with date and input order as tie breakers."""
    normalized = _normalize_entries(entries)
    eligible = [
        (index, row) for index, row in enumerate(normalized)
        if row["ai_summary"] and row["diary_text"]
    ]
    if not eligible:
        raise WeeklyComicAnalysisError("분석 가능한 ai_summaries와 일기 원문이 없습니다.")
    ranked = sorted(eligible, key=lambda pair: (-pair[1]["emotion_rate"], pair[1]["date"], pair[0]))
    selected_indices = set()
    selected_dates = set()
    for index, row in ranked:
        # The analysis schema links scenes by date, so select one diary per date.
        if row["date"] in selected_dates:
            continue
        selected_indices.add(index)
        selected_dates.add(row["date"])
        if len(selected_indices) >= limit:
            break
    selected = [row for index, row in eligible if index in selected_indices]
    if not selected:
        raise WeeklyComicAnalysisError("emotion_rate 기준으로 선정된 유효 일기가 없습니다.")
    return selected


def _four_chronological_groups(entries: list[dict]) -> list[list[dict]]:
    """부족한 컷은 감정 강도가 높은 기록에 배정하고 날짜순을 유지한다."""
    if not entries:
        raise WeeklyComicAnalysisError("분석할 주간 일기 요약이 없습니다.")
    if len(entries) < 4:
        ranked = sorted(entries, key=lambda row: (-row["emotion_rate"], row["date"]))
        expanded = list(entries)
        for index in range(4 - len(entries)):
            expanded.append(ranked[index % len(ranked)])
        expanded.sort(key=lambda row: row["date"])
        return [[entry] for entry in expanded]
    return [[entry] for entry in entries]


def _group_source(group: list[dict]) -> dict:
    return {
        "date": group[0]["date"],
        "dates": [row["date"] for row in group],
        "diary_summaries": [
            {
                "date": row["date"],
                "diary_id": row["diary_id"],
                "diary_text": row["diary_text"],
                "summary": row["ai_summary"],
                "emotion": row["emotion"],
                "keywords": row["keywords"],
                "emotion_rate": row["emotion_rate"],
            }
            for row in group if row["diary_text"]
        ],
    }


def analyze_weekly_diaries(entries: list[dict], user_profile: dict | None = None) -> WeeklyComicAnalysis:
    """emotion_rate로 일기를 선정하고 ai_summaries 중심으로 네 장면을 구성한다."""
    normalized = select_weekly_diaries_by_emotion_rate(entries)
    groups = _four_chronological_groups(normalized)
    sources = [_group_source(group) for group in groups]
    if settings.use_mock_llm:
        return _validate_and_ground_analysis(
            _mock_analysis(sources),
            sources,
            user_gender=(user_profile or {}).get("gender"),
            user_age=(user_profile or {}).get("age"),
        )

    # ai_summary drives scene selection; original_text corroborates the selected facts.
    unique_diaries = []
    seen_diaries = set()
    for source in sources:
        for row in source["diary_summaries"]:
            identity = row["diary_id"] or f"{row['date']}:{row['diary_text']}"
            if identity in seen_diaries:
                continue
            seen_diaries.add(identity)
            unique_diaries.append({
                "diary_id": row["diary_id"],
                "date": row["date"],
                "original_text": row["diary_text"],
                "ai_summary": row["summary"],
                "analyzed_emotion": row["emotion"],
                "analyzed_keywords": row["keywords"],
            })
    input_text = json.dumps(
        {
            "diary_entries": unique_diaries,
            "suggested_panel_dates": [group[0]["date"] for group in groups],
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
        raise WeeklyComicAnalysisError("일기 원문 입력이 장면 분석 가능한 길이를 넘었습니다. 원문을 줄이지 않고는 안전하게 처리할 수 없습니다.")

    try:
        response = client.responses.parse(
            model=model.advanced,
instructions=(
    "Create exactly four chronological comic panels from the supplied diary entries. Korean personal names and nicknames may remain unchanged.\n"
    "- summary is a separate user-facing weekly story: write a natural, concise Korean synthesis of the supplied ai_summary values and the week's emotional flow. Do not put image prompts, aspect ratios, panel/grid layout, or technical instructions in summary.\n"
    "- Use ai_summary as the exact source for selecting diary events and scene actions.\n"
    "- Use original_text only to corroborate the selected summary; do not mine unrelated details from it.\n"
    "- Every scene fact must be supported by both ai_summary and original_text. If they conflict, omit the disputed detail.\n"
    "- If fewer than four diaries are supplied, use every diary and fill remaining panels with related views of the same recorded events. This is not a request for new stories.\n"
    "- For repeated dates, vary the visual focus (participants together, a recorded key object, or the recorded action) or camera framing. Use only supported details; do not imply new actions, time, places or reactions. If details are sparse, vary framing of the same moment.\n"
    "- Translate each chosen view into concise English action. Keep all views connected to their source event.\n"
    "- analyzed_emotion and analyzed_keywords are visual cues only when supported by both sources. emotion_rate ranks diary selection; never infer emotion from its score.\n"
    "- Never invent, replace, infer, or embellish any fact.\n"
    "- Each panel uses exactly one supplied diary date; return that exact date. Never merge dates.\n"
    "- Entries are selected by emotion_rate. Return exactly four scenes; when fewer than four dates are available, include each date at least once. suggested_panel_dates is a suggested allocation; choose repeats by meaningful recorded detail.\n"
    "- Use only emotions supported by both summary and original text; otherwise use a neutral expression.\n"
    "- Keep action concise and grounded; include no unsupported person, action, object, location or emotion.\n"
    "- display_summary is a concise Korean caption of this panel's actual focus, matching action. Avoid identical generic captions for reused dates.\n"
    "- action is a concise English rendering of the chosen supported view; preserve names/nicknames exactly. Do not add facts. Return protagonist description in concise English.\n"
    "- If the diary author appears, use the supplied gender consistently in all panels; if absent, keep the author gender-neutral. Never guess missing profile details.\n"
    "- Do not force people appearing on different dates to have identical appearances. Keep only the diary author's supplied gender consistent.\n"
    "- Order scenes by diary date; preserve source order for same-date scenes. One landscape 10:7 page, four equal panels in a 2x2 grid. No text, dates, numbers, logos, watermark, or speech/thought bubbles."
),
            input=input_text,
            text_format=WeeklyComicAnalysis,
        )
    except Exception as error:
        logger.exception(
            "timestamp=%s stage=scene_analysis error_type=%s file=weekly_comic_analyzer.py function=analyze_weekly_diaries message=%s",
            datetime.now(timezone.utc).isoformat(),
            type(error).__name__, error,
        )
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
        user_age=(user_profile or {}).get("age"),
    )


def _validate_and_ground_analysis(
    analysis: WeeklyComicAnalysis,
    sources: list[dict],
    user_gender: str | None = None,
    user_age: int | None = None,
) -> WeeklyComicAnalysis:
    """날짜를 정확히 대조하고, 장면 사실과 분석 보조값을 원본 일기에서 고정한다."""
    entries_by_date = {
        entry["date"]: entry
        for source in sources
        for entry in source["diary_summaries"]
    }
    if len(analysis.panels) != 4:
        raise WeeklyComicAnalysisError("주간 장면은 정확히 네 컷이어야 합니다.")
    # Reject ungrounded dates first, then stably sort whole panel records so each
    # action, emotion, summary, and other scene data stays attached to its date.
    dated_panels = []
    for original_index, panel in enumerate(analysis.panels):
        event_date = panel.event_date.isoformat()
        source_entry = entries_by_date.get(event_date)
        if source_entry is None:
            raise WeeklyComicAnalysisError("장면 날짜가 원본 DB 일기 날짜와 일치하지 않습니다.")
        dated_panels.append((event_date, original_index, panel))
    dated_panels.sort(key=lambda item: (item[0], item[1]))
    ordered_panels = [panel for _, _, panel in dated_panels]
    panel_dates = [event_date for event_date, _, _ in dated_panels]
    panels = []
    if len(entries_by_date) >= 4 and len(set(panel_dates)) != 4:
        raise WeeklyComicAnalysisError("일기가 네 개 이상이면 네 날짜의 장면을 각각 선택해야 합니다.")
    if len(entries_by_date) < 4 and set(panel_dates) != set(entries_by_date):
        raise WeeklyComicAnalysisError("선정된 일기의 날짜가 장면 구성에서 누락되었습니다.")

    for index, panel in enumerate(ordered_panels, start=1):
        source_entry = entries_by_date.get(panel.event_date.isoformat())
        if source_entry is None:
            raise WeeklyComicAnalysisError("장면 날짜가 원본 DB 일기 날짜와 일치하지 않습니다.")
        source_text = source_entry.get("diary_text", "").strip()
        if not source_text:
            raise WeeklyComicAnalysisError("선택된 날짜의 실제 일기 원문이 비어 있습니다.")
        safe_action = panel.action.strip()
        if not safe_action:
            raise WeeklyComicAnalysisError("원문 근거가 있는 장면 설명을 만들지 못했습니다.")
        characters = [
            character[:80] for character in panel.characters
            if character.strip()
            and character.casefold() in source_text.casefold()
        ][:8]
        emotion = panel.emotion.strip() or "Not specified"
        try:
            emotion_rate = min(10, max(1, int(panel.emotion_intensity)))
        except (TypeError, ValueError):
            emotion_rate = 3
        keywords = [value[:40] for value in source_entry.get("keywords", []) if value][:8]
        source_summary = str(source_entry.get("summary") or "").strip()
        if not source_summary:
            raise WeeklyComicAnalysisError("장면의 ai_summaries가 비어 있습니다.")
        # Repeated dates can show different views of the same event. The LLM
        # caption describes the panel focus and is instructed to match action.
        caption = panel.display_summary.strip()
        display_summary = caption if _HANGUL_RE.search(caption) else source_summary
        if len(display_summary) > 180:
            display_summary = display_summary[:177].rstrip() + "..."
        location = panel.location.strip()
        if not location or location.casefold() == "unspecified" or location.casefold() not in source_text.casefold():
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
    age_clause = f" age {user_age}" if isinstance(user_age, int) and 0 <= user_age <= 120 else ""
    if gender:
        protagonist = f"If shown, diary author is{age_clause} {gender}-presenting in every panel; no stereotypes or unsupported traits."
    else:
        protagonist = f"If shown, diary author is{age_clause} gender-neutral in every panel; do not assign gender or add an unrecorded person."
    summary = analysis.summary.strip()
    if not is_weekly_story_summary(summary):
        summary = generate_weekly_story_summary([
            {
                "date": entry.get("date"),
                "diary_id": entry.get("diary_id"),
                "ai_summary": entry.get("summary"),
            }
            for source in sources
            for entry in source.get("diary_summaries", [])
        ])
    summary = summary[:300]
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
                "일기 원문이 장면 필드 제한보다 길어 핵심 내용을 자르지 않고는 안전하게 전달할 수 없습니다."
            )
        lead_entry = source["diary_summaries"][0] if source["diary_summaries"] else {}
        action = source_summary
        panels.append(WeeklyComicAnalysisPanel(
            panel_number=index,
            event_date=date.fromisoformat(source["date"]),
            emotion=lead_entry.get("emotion") or "Not specified",
            emotion_intensity=3,
            keywords=lead_entry.get("keywords") or [],
            characters=[],
            location="unspecified",
            action=action[:220],
            mood="Follow only the documented diary event",
            display_summary=source_summary[:180] or "기록된 장면",
        ))
    return WeeklyComicAnalysis(
        summary=_fallback_weekly_story([
            {
                "date": entry.get("date"),
                "diary_id": entry.get("diary_id"),
                "ai_summary": entry.get("summary"),
            }
            for source in sources
            for entry in source.get("diary_summaries", [])
        ]),
        panels=panels,
        protagonist_description="Show only people confirmed by the diary summaries; do not invent appearances.",
    )
