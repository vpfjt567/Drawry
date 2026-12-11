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
            "content": str(item.get("content") or "").strip(),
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
        "diary_entries": [
            {"date": row["date"], "content": row["content"]}
            for row in group if row["content"]
        ],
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

    # 일기 원문은 실제 사건의 근거로, 감정·키워드는 장면 우선순위 분석값으로 전달한다.
    input_text = json.dumps(
        [
            {
                "panel_number": index,
                "dates_in_order": source["dates"],
                "diary_entries": source["diary_entries"],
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
    "Analyze the weekly diary JSON and generate exactly four scene plans.\n"
    "- Always create four scenes, regardless of the number of diary entries.\n"
    "- Analyze the entire week and select the four most meaningful scenes.\n"
    "- Use diary dates, analyzed emotions, emotion intensity, keywords, and the user's gender and age.\n"
    "- Arrange scenes chronologically and connect them into one coherent story.\n"
    "- Combine entries from different dates when appropriate; do not assign a representative date to combined scenes.\n"
    "- Prioritize important keywords and omit less relevant ones when necessary.\n"
    "- Treat keywords and emotions as equally important: keywords define scene content, while emotions shape expression and atmosphere.\n"
    "- Represent keywords directly or symbolically without changing their original meaning.\n"
    "- Never invent events, actions, situations, emotions, relationships, or people absent from the diary analysis.\n"
    "- When information is insufficient, create a simple scene using only confirmed details.\n"
    "- Include locations and props only when relevant to the diary content or necessary to depict the scene.\n"
    "- Follow the user's gender and age from the users database; never guess missing values.\n"
    "- Generate a new protagonist appearance each week, but keep the face, hairstyle, and body type consistent across all four panels.\n"
    "- Clothing may change according to each scene.\n"
    "- Include side characters only if they appear in the AI keyword analysis; keep recurring characters visually consistent.\n"
    "- The protagonist does not need to appear in every panel. Choose character presence, size, and placement to suit the scene while keeping the main focus clear.\n"
    "- The same character may appear multiple times in one panel when appropriate for scene communication.\n"
    "- Apply the user's selected database theme consistently across all panels; colors and atmosphere may vary according to emotion.\n"
    "- Create one landscape page with a 10:7 aspect ratio and four equal panels in a 2x2 grid.\n"
    "- Arrange panels chronologically and use clearly visible panel borders.\n"
    "- Do not include dates, text, numbers, logos, watermarks, speech bubbles, or thought bubbles in the image.\n"
    "- Write summary in short, natural Korean as a friendly comment about the week's main events and emotional flow.\n"
    "- Use a user-friendly tone, such as '이번 한 주는 ~~~한 주였어요!'.\n"
    "- Never invent events or causes of emotional changes in the summary."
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
        action = panel.action.strip()
        # Require explicit keyword anchors before trusting free-form scene prose.
        # If the model omitted them, use a terse keyword-grounded fallback.
        anchored = bool(keywords_text) and all(
            keyword.casefold() in action.casefold()
            for keyword in source["keywords"]
        )
        safe_action = action if anchored else (
            f"Clearly depict these keyword concepts: {keywords_text}; express {source['emotion']} through color and pose."
            if keywords_text
            else f"Use a minimal abstract composition expressing only {source['emotion']} through color and pose."
        )
        panels.append(WeeklyComicAnalysisPanel(
            panel_number=index,
            event_date=date.fromisoformat(source["date"]),
            emotion=source["emotion"],
            emotion_intensity=source["emotion_intensity"],
            keywords=source["keywords"],
            characters=characters,
            location=location,
            action=safe_action[:220],
            mood=f"{source['emotion']} at intensity {source['emotion_intensity']}/5",
        ))

    # The LLM comment and panel action are intentionally retained: they translate
    # the approved emotion/keyword inputs into user-facing language and drawable scenes.
    protagonist = "A simple neutral diary-author avatar, visually identical in every panel; no defining physical traits."
    summary = analysis.summary.strip()[:300]
    source_emotions = list(dict.fromkeys(
        term.strip()
        for source in sources
        for term in source["emotion"].split("/")
        if term.strip()
    ))
    source_keywords = [keyword for source in sources for keyword in source["keywords"]]
    has_source_emotion = any(emotion.casefold() in summary.casefold() for emotion in source_emotions)
    has_source_keyword = not source_keywords or any(
        keyword.casefold() in summary.casefold() for keyword in source_keywords
    )
    if not summary or not has_source_emotion or not has_source_keyword:
        summary = _mock_summary(sources)
    return WeeklyComicAnalysis(summary=summary, panels=panels, protagonist_description=protagonist)


def _mock_analysis(sources: list[dict]) -> WeeklyComicAnalysis:
    panels = []
    for index, source in enumerate(sources, start=1):
        keywords_text = ", ".join(source["keywords"])
        action = (
            f"Clearly depict these keyword concepts: {keywords_text}; express {source['emotion']} through color and pose."
            if keywords_text
            else f"Use a minimal abstract composition expressing only {source['emotion']} through color and pose."
        )
        panels.append(WeeklyComicAnalysisPanel(
            panel_number=index,
            event_date=date.fromisoformat(source["date"]),
            emotion=source["emotion"],
            emotion_intensity=source["emotion_intensity"],
            keywords=source["keywords"],
            characters=["diary_author_avatar"],
            location="unspecified",
            action=action[:220],
            mood=f"{source['emotion']} at intensity {source['emotion_intensity']}/5",
        ))
    return WeeklyComicAnalysis(
        summary=_mock_summary(sources)[:300],
        panels=panels,
        protagonist_description="A simple neutral diary-author avatar, visually identical in every panel; no defining physical traits.",
    )


def _mock_summary(sources: list[dict]) -> str:
    emotions = list(dict.fromkeys(
        term.strip()
        for source in sources
        for term in source["emotion"].split("/")
        if term.strip()
    ))
    keywords = list(dict.fromkeys(keyword for source in sources for keyword in source["keywords"]))
    if len(emotions) > 1:
        emotion_comment = f"감정은 {emotions[0]}에서 {emotions[-1]}으로 이어졌어요."
    elif emotions:
        emotion_comment = f"'{emotions[0]}' 감정이 주로 나타났어요."
    else:
        emotion_comment = "감정 분석값이 없어요."
    if keywords:
        topics = ", ".join(keywords[:6])
        return f"이번 주에는 '{topics}'라는 키워드가 나타났고, {emotion_comment}"
    return f"이번 주 기록에서는 {emotion_comment}"
