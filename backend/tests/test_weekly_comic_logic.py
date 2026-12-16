import base64
from datetime import date, timedelta
from io import BytesIO
from types import SimpleNamespace

import pytest
from PIL import Image
from pydantic import ValidationError

from backend.app.core.errors import AppError
from backend.app.schemas.weekly_comics import (
    WeeklyComicAnalysis,
    WeeklyComicAnalysisPanel,
    WeeklyComicQualityReview,
)
from backend.app.services import weekly_comic_analyzer
from backend.app.services.weekly_comic_analyzer import WeeklyComicAnalysisError
from backend.app.services import theme_image_generator, weekly_comic_quality
from backend.app.services.weekly_comic_prompt import (
    build_weekly_comic_prompt,
    validate_weekly_comic_prompt,
)
from backend.app.services.weekly_comic_service import (
    _build_fact_checked_panel_prompts,
    _generate_image_after_preflight,
    default_week,
    week_bounds,
)
from backend.app.services import weekly_comic_service


def _panel(index: int, *, keywords: list[str] | None = None) -> WeeklyComicAnalysisPanel:
    return WeeklyComicAnalysisPanel(
        panel_number=index,
        event_date=date(2026, 12, index),
        emotion="Joy",
        emotion_intensity=3,
        keywords=keywords or ["park"],
        characters=["diary_author_avatar"],
        location="unspecified",
        action="Show only the diary's documented park visit.",
        mood="Warm and calm",
        display_summary="공원에 다녀왔어요.",
    )


def _analysis() -> WeeklyComicAnalysis:
    return WeeklyComicAnalysis(
        summary="공원에 다녀온 한 주였어요.",
        panels=[_panel(index) for index in range(1, 5)],
        protagonist_description="A simple neutral avatar with the same outfit in every panel.",
    )


def test_week_bounds_are_monday_through_sunday_and_clip_current_week() -> None:
    assert week_bounds(date(2026, 12, 9), today=date(2026, 12, 10)) == (
        date(2026, 12, 7),
        date(2026, 12, 10),
    )


def test_default_week_is_previous_completed_week() -> None:
    assert default_week(today=date(2026, 12, 10)) == (date(2026, 11, 30), date(2026, 12, 6))


def test_future_week_is_rejected() -> None:
    with pytest.raises(AppError) as error:
        week_bounds(date(2026, 12, 14), today=date(2026, 12, 10))
    assert error.value.code == "WEEKLY_COMIC_FUTURE_WEEK"


def test_prompt_contains_four_panel_layout_theme_and_no_text_rules() -> None:
    prompt = build_weekly_comic_prompt(_analysis(), "Watercolor", "Soft watercolor illustration")
    assert "10:7" in prompt
    assert "four equal 2x2 panels" in prompt
    assert "1TL" in prompt
    assert "4BR" in prompt
    assert "never render dates, text, numbers, bubbles" in prompt
    assert "Show only the diary's documented park visit" in prompt
    assert "공원에 다녀왔어요." not in prompt
    assert "One DB theme across all panels" in prompt
    assert prompt.count("Soft watercolor illustration") == 1
    assert "mood=" not in prompt and "characters=" not in prompt and "location=" not in prompt
    assert len(prompt) <= 2048


@pytest.mark.parametrize(
    ("gender", "expected_phrase"),
    [
        ("male", "male-presenting"),
        ("female", "female-presenting"),
        (None, "gender-neutral"),
    ],
)
def test_database_gender_is_consistent_or_neutral_in_all_panels(
    monkeypatch: pytest.MonkeyPatch,
    gender: str | None,
    expected_phrase: str,
) -> None:
    monkeypatch.setattr(weekly_comic_analyzer.settings, "use_mock_llm", True)
    profile = {"gender": gender} if gender else {}
    result = weekly_comic_analyzer.analyze_weekly_diaries(
        [{"date": date(2026, 12, 1), "diary_text": "아침을 먹었다.",
          "ai_summary": "Ate breakfast.", "emotion": "Calm", "emotion_rate": 3}],
        profile,
    )
    prompt = build_weekly_comic_prompt(result, "Watercolor", "Soft watercolor")

    assert expected_phrase in result.protagonist_description
    assert "in every panel" in result.protagonist_description
    assert prompt.count("One DB theme across all panels") == 1


@pytest.mark.parametrize("length", [2047, 2048])
def test_weekly_prompt_length_boundary_accepts_up_to_2048(length: int) -> None:
    assert validate_weekly_comic_prompt("a" * length) == length


def test_weekly_prompt_length_boundary_rejects_2049() -> None:
    with pytest.raises(ValueError, match="2,048"):
        validate_weekly_comic_prompt("a" * 2049)


def test_long_theme_style_is_not_modified_and_over_limit_prompt_is_rejected() -> None:
    style = "Crayon paper texture; " + "soft decorative flourishes " * 200
    with pytest.raises(ValueError, match="2,048"):
        build_weekly_comic_prompt(_analysis(), "Crayon", style)


def test_database_theme_style_is_inserted_verbatim_once() -> None:
    style = "  Crayon paper texture; soft colored strokes.  "
    prompt = build_weekly_comic_prompt(_analysis(), "", style)

    assert prompt.count(style) == 1
    assert "One DB theme across all panels" in prompt


def test_invalid_prompt_is_blocked_before_image_api(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = []
    monkeypatch.setattr(
        weekly_comic_service,
        "generate_image_with_retries",
        lambda prompt: calls.append(prompt),
    )

    with pytest.raises(ValueError, match="2,048"):
        _generate_image_after_preflight("a" * 2049)

    assert calls == []


def test_weekly_preflight_sends_valid_prompt_to_generator(monkeypatch: pytest.MonkeyPatch) -> None:
    captured = []

    def fake_generator(prompt):
        captured.append(prompt)
        return SimpleNamespace(image_data_uri="mock", api_retries=0)

    monkeypatch.setattr(weekly_comic_service, "generate_image_with_retries", fake_generator)
    _generate_image_after_preflight("a" * 2000)

    assert len(captured) == 1
    assert len(captured[0]) == 2000


def test_weekly_translation_preserves_korean_people_names_and_nicknames(monkeypatch: pytest.MonkeyPatch) -> None:
    parsed_results = iter([
        weekly_comic_analyzer._EnglishWeeklySources(entries=[
            weekly_comic_analyzer._EnglishDiarySummary(
                date="2026-12-01",
                summary="Had fun with 형승이.",
                emotion="Joy",
                keywords=["형승"],
                emotion_rate=4,
            )
        ]),
        weekly_comic_analyzer._TranslationFidelity(
            facts_preserved=True,
            names_and_relationships_preserved=True,
            non_name_text_is_english=True,
            negation_and_time_preserved=True,
            emotions_and_keywords_preserved=True,
            unsupported_facts=False,
        ),
    ])
    captured_instructions = []

    def fake_parse(**kwargs):
        captured_instructions.append(kwargs["instructions"])
        return SimpleNamespace(output_parsed=next(parsed_results))

    monkeypatch.setattr(weekly_comic_analyzer, "gpt_num_tokens", lambda *_args: 1)
    monkeypatch.setattr(
        weekly_comic_analyzer,
        "client",
        SimpleNamespace(responses=SimpleNamespace(parse=fake_parse)),
    )
    result = weekly_comic_analyzer.translate_weekly_sources([{
        "date": date(2026, 12, 1),
        "ai_summary": "형승이랑 재미있게 놀았다.",
        "diary_text": "형승이랑 아이스크림을 먹었다.",
        "diary_id": "diary-1",
        "emotion": "기쁨",
        "keywords": ["형승"],
        "emotion_rate": 4,
    }])

    assert result[0]["ai_summary"] == "Had fun with 형승이."
    assert result[0]["keywords"] == ["형승"]
    assert result[0]["diary_text"] == "형승이랑 아이스크림을 먹었다."
    assert result[0]["diary_id"] == "diary-1"
    assert "do not translate or romanize" in captured_instructions[0]
    assert "may remain in their original Korean spelling" in captured_instructions[1]


def test_sparse_week_expands_one_diary_to_four_panels_without_new_events(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(weekly_comic_analyzer.settings, "use_mock_llm", True)
    start = date(2026, 11, 30)
    rows = [{
        "date": start,
        "diary_text": "Ate ice cream with Hyungsung.",
        "ai_summary": "Ate ice cream with Hyungsung.",
        "emotion": "Joy",
        "emotion_rate": 4,
        "keywords": ["ice cream", "Hyungsung"],
    }]

    result = weekly_comic_analyzer.analyze_weekly_diaries(rows)
    prompt = build_weekly_comic_prompt(result, "Watercolor", "Soft watercolor")

    assert len(result.panels) == 4
    assert [panel.panel_number for panel in result.panels] == [1, 2, 3, 4]
    assert [panel.event_date for panel in result.panels] == [start] * 4
    assert prompt.count("Ate ice cream with Hyungsung") == 4
    assert "Went to a party" not in prompt
    assert "party" not in prompt.lower()
    assert all(panel.emotion == "Joy" and panel.emotion_intensity == 3 for panel in result.panels)
    assert all(panel.keywords == ["ice cream", "Hyungsung"] for panel in result.panels)


def test_original_diary_without_ai_summary_is_not_eligible(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(weekly_comic_analyzer.settings, "use_mock_llm", True)
    with pytest.raises(WeeklyComicAnalysisError, match="ai_summaries"):
        weekly_comic_analyzer.analyze_weekly_diaries([{
            "date": date(2026, 12, 1),
            "diary_text": "형승이와 아이스크림을 먹었다.",
            "ai_summary": "",
            "emotion_rate": 3,
        }])


def test_emotion_rate_selects_highest_diaries_then_orders_them_by_date() -> None:
    diaries = [{
        "date": date(2026, 12, day),
        "diary_id": f"diary-{day}",
        "diary_text": f"event {day}",
        "ai_summary": f"summary {day}",
        "emotion_rate": score,
    } for day, score in [(1, 2), (2, 9), (3, 5), (4, 8), (5, 10), (6, 1)]]

    selected = weekly_comic_analyzer.select_weekly_diaries_by_emotion_rate(diaries)

    assert [row["diary_id"] for row in selected] == ["diary-2", "diary-3", "diary-4", "diary-5"]
    assert [row["emotion_rate"] for row in selected] == [9, 5, 8, 10]


def test_equal_emotion_rate_uses_date_and_missing_rate_fails() -> None:
    diaries = [{
        "date": date(2026, 12, day), "diary_text": "event", "ai_summary": "summary",
        "emotion_rate": 7,
    } for day in (3, 1, 2)]
    selected = weekly_comic_analyzer.select_weekly_diaries_by_emotion_rate(diaries)
    assert [row["date"] for row in selected] == ["2026-12-01", "2026-12-02", "2026-12-03"]
    with pytest.raises(WeeklyComicAnalysisError, match="emotion_rate"):
        weekly_comic_analyzer.select_weekly_diaries_by_emotion_rate([{
            "date": date(2026, 12, 1), "diary_text": "event", "ai_summary": "summary",
        }])


def test_same_date_uses_highest_emotion_rate_diary_only() -> None:
    diaries = [
        {"date": date(2026, 12, 1), "diary_id": "lower", "diary_text": "first",
         "ai_summary": "first summary", "emotion_rate": 4},
        {"date": date(2026, 12, 1), "diary_id": "higher", "diary_text": "second",
         "ai_summary": "second summary", "emotion_rate": 9},
    ]

    selected = weekly_comic_analyzer.select_weekly_diaries_by_emotion_rate(diaries)

    assert [row["diary_id"] for row in selected] == ["higher"]


def test_scene_json_is_grounded_to_source_analysis() -> None:
    sources = [
        {"date": f"2026-12-0{index}", "dates": [f"2026-12-0{index}"], "diary_summaries": [
            {"date": f"2026-12-0{index}", "diary_id": f"diary-{index}",
             "diary_text": f"diary original event {index}", "summary": f"different secondary summary {index}",
             "emotion": f"Emotion {index}", "emotion_rate": index, "keywords": [f"keyword {index}"]}
        ]}
        for index in range(1, 5)
    ]
    hallucinated = WeeklyComicAnalysis(
        summary="검증 요약",
        protagonist_description="A neutral avatar.",
        panels=[
            WeeklyComicAnalysisPanel(
                panel_number=index,
                event_date=date(2026, 12, index),
                emotion="엉뚱한 감정",
                emotion_intensity=5,
                keywords=["새 키워드"],
                characters=["모르는 사람"],
                location="파리",
                action="새로운 사건",
                mood="과장된 분위기",
                display_summary="새로운 사건이 있었어요.",
            )
            for index in range(1, 5)
        ],
    )

    grounded = weekly_comic_analyzer._validate_and_ground_analysis(hallucinated, sources)

    assert [panel.event_date for panel in grounded.panels] == [date(2026, 12, index) for index in range(1, 5)]
    assert [panel.emotion for panel in grounded.panels] == ["엉뚱한 감정"] * 4
    assert [panel.keywords for panel in grounded.panels] == [["keyword 1"], ["keyword 2"], ["keyword 3"], ["keyword 4"]]
    assert all(panel.characters == [] for panel in grounded.panels)
    assert all(panel.location == "unspecified" for panel in grounded.panels)
    assert all(panel.action == "새로운 사건" for panel in grounded.panels)
    assert "새로운 사건" not in grounded.summary
    assert "gender-neutral" in grounded.protagonist_description.lower()


@pytest.mark.parametrize(
    ("dates", "expected"),
    [
        ([1, 2, 3, 4], [1, 2, 3, 4]),
        ([4, 3, 2, 1], [1, 2, 3, 4]),
        ([2, 4, 1, 3], [1, 2, 3, 4]),
    ],
    ids=["already-chronological", "reverse-order", "mixed-order"],
)
def test_scene_panels_are_stably_sorted_by_source_date(dates: list[int], expected: list[int]) -> None:
    sources = [{
        "date": f"2026-12-0{index}",
        "diary_summaries": [{
            "date": f"2026-12-0{index}",
            "diary_id": f"diary-{index}",
            "diary_text": f"recorded event {index}",
            "summary": "summary",
            "emotion": "Joy",
            "emotion_rate": 3,
            "keywords": [],
        }],
    } for index in range(1, 5)]
    analysis = _analysis().model_copy(update={
        "panels": [
            _panel(index).model_copy(update={
                "event_date": date(2026, 12, event_day),
                "action": f"recorded action {event_day} from source {event_day}",
                "display_summary": f"장면 {event_day}",
            })
            for index, event_day in enumerate(dates, start=1)
        ],
    })

    grounded = weekly_comic_analyzer._validate_and_ground_analysis(analysis, sources)

    assert [panel.event_date.day for panel in grounded.panels] == expected
    assert [panel.panel_number for panel in grounded.panels] == [1, 2, 3, 4]
    assert [panel.action for panel in grounded.panels] == [
        f"recorded action {event_day} from source {event_day}" for event_day in expected
    ]


def test_same_date_scenes_keep_llm_order_after_stable_sort() -> None:
    sources = [{
        "date": f"2026-12-0{index}",
        "diary_summaries": [{
            "date": f"2026-12-0{index}", "diary_id": f"diary-{index}",
            "diary_text": f"recorded event {index}", "summary": "summary",
            "emotion": "Joy", "emotion_rate": 3, "keywords": [],
        }],
    } for index in (1, 2)]
    dates = [2, 1, 1, 2]
    analysis = _analysis().model_copy(update={
        "panels": [
            _panel(index).model_copy(update={
                "event_date": date(2026, 12, event_day),
                "action": f"scene in source day {event_day}, original slot {index}",
            })
            for index, event_day in enumerate(dates, start=1)
        ],
    })

    grounded = weekly_comic_analyzer._validate_and_ground_analysis(analysis, sources)

    assert [panel.event_date.day for panel in grounded.panels] == [1, 1, 2, 2]
    assert [panel.action for panel in grounded.panels] == [
        "scene in source day 1, original slot 2",
        "scene in source day 1, original slot 3",
        "scene in source day 2, original slot 1",
        "scene in source day 2, original slot 4",
    ]


def test_scene_with_date_absent_from_diaries_fails_without_replacement() -> None:
    sources = [{
        "date": f"2026-12-0{index}",
        "diary_summaries": [{
            "date": f"2026-12-0{index}", "diary_id": f"diary-{index}",
            "diary_text": f"recorded event {index}", "summary": "summary",
            "emotion": "Joy", "emotion_rate": 3, "keywords": [],
        }],
    } for index in range(1, 5)]
    analysis = _analysis().model_copy(update={
        "panels": [
            _panel(index).model_copy(update={
                "event_date": date(2026, 12, 9 if index == 4 else index),
            })
            for index in range(1, 5)
        ],
    })

    with pytest.raises(WeeklyComicAnalysisError, match="원본 DB 일기 날짜"):
        weekly_comic_analyzer._validate_and_ground_analysis(analysis, sources)


def test_missing_scene_date_fails_schema_validation() -> None:
    data = _panel(1).model_dump()
    data.pop("event_date")

    with pytest.raises(ValidationError):
        WeeklyComicAnalysisPanel.model_validate(data)


def test_fact_checked_prompts_use_original_and_fix_only_the_failed_panel(monkeypatch: pytest.MonkeyPatch) -> None:
    analysis = _analysis()
    sources = [{
        "date": f"2026-12-0{index}",
        "diary_summaries": [{
            "date": f"2026-12-0{index}",
            "diary_id": f"diary-{index}",
            "diary_text": f"형승이와 아이스크림을 먹었다. 기록 {index}",
            "summary": "Ate ice cream with 형승이.",
            "emotion": "Joy",
            "emotion_rate": 4,
            "keywords": ["beach", "party"],
        }],
    } for index in range(1, 5)]
    calls = []

    def fake_verify(candidates):
        calls.append(candidates)
        if len(calls) == 1:
            return [
                SimpleNamespace(
                    panel_number=item["panel_number"],
                    verdict="FIX" if item["panel_number"] == 1 else "PASS",
                    supported_evidence=["형승이와 아이스크림을 먹었다."],
                    summary_evidence=["Ate ice cream with 형승이."],
                    corrected_action="Eating ice cream with 형승이.",
                    issue=None,
                ) for item in candidates
            ]
        return [SimpleNamespace(
            panel_number=item["panel_number"], verdict="PASS",
            supported_evidence=["형승이와 아이스크림을 먹었다."],
            summary_evidence=["Ate ice cream with 형승이."],
            corrected_action=None, issue=None,
        ) for item in candidates]

    monkeypatch.setattr(weekly_comic_service, "verify_weekly_panel_prompts", fake_verify)
    checked_analysis, prompts, errors, evidence, retry_prompts = _build_fact_checked_panel_prompts(
        analysis, sources, "soft watercolor style",
    )

    assert len(calls) == 2
    assert len(calls[0]) == 4 and len(calls[1]) == 1
    assert checked_analysis.panels[0].action == "Eating ice cream with 형승이."
    assert all(prompt and "beach party" not in prompt for prompt in prompts)
    assert not errors
    assert {item["source_diary_id"] for item in evidence} == {f"diary-{i}" for i in range(1, 5)}
    assert retry_prompts == prompts
    assert len(prompts[0]) <= 2048


def test_fact_checked_prompts_accept_raw_database_source_rows(monkeypatch: pytest.MonkeyPatch) -> None:
    analysis = _analysis()
    sources = [{
        "date": date(2026, 12, index),
        "diary_id": f"raw-{index}",
        "diary_text": f"형승이와 아이스크림을 먹었다. 기록 {index}",
        "ai_summary": "Ate ice cream with 형승이.",
        "emotion": "Joy",
        "emotion_rate": 4,
        "keywords": ["party"],
    } for index in range(1, 5)]

    def fake_verify(candidates):
        return [SimpleNamespace(
            panel_number=item["panel_number"], verdict="PASS",
            supported_evidence=["형승이와 아이스크림을 먹었다."],
            summary_evidence=["Ate ice cream with 형승이."],
            corrected_action=None, issue=None,
        ) for item in candidates]

    monkeypatch.setattr(weekly_comic_service, "verify_weekly_panel_prompts", fake_verify)
    _, prompts, errors, evidence, _ = _build_fact_checked_panel_prompts(
        analysis, sources, "soft watercolor style",
    )

    assert not errors
    assert len(evidence) == 4
    assert {item["source_diary_id"] for item in evidence} == {f"raw-{i}" for i in range(1, 5)}
    assert all(prompt and "unrelated party" not in prompt for prompt in prompts)


def test_fact_verdict_requires_exact_source_evidence(monkeypatch: pytest.MonkeyPatch) -> None:
    candidate = {
        "panel_number": 1,
        "diary_date": "2026-12-01",
        "source_diary_id": "diary-1",
        "original_text": "친구와 산책했다.",
        "ai_summary": "Went swimming at the beach.",
        "analyzed_emotion": "Joy",
        "analyzed_keywords": ["beach"],
        "prompt": "Walk with a friend.",
    }
    monkeypatch.setattr(weekly_comic_quality, "gpt_num_tokens", lambda *_: 1)
    monkeypatch.setattr(
        weekly_comic_quality,
        "client",
        SimpleNamespace(responses=SimpleNamespace(parse=lambda **_: SimpleNamespace(
            output_parsed=weekly_comic_quality.WeeklyPromptFactReview(panels=[
                weekly_comic_quality.WeeklyPromptFactVerdict(
                    panel_number=1, verdict="PASS", supported_evidence=["수영하러 바다에 갔다."],
                ),
            ])
        ))),
    )

    verdict = weekly_comic_quality.verify_weekly_panel_prompts([candidate])[0]
    assert verdict.verdict == "FAIL"


def test_fact_verdict_requires_exact_quotes_from_summary_and_original(monkeypatch: pytest.MonkeyPatch) -> None:
    candidate = {
        "panel_number": 1,
        "diary_date": "2026-12-01",
        "source_diary_id": "diary-1",
        "original_text": "친구와 공원에서 산책했다.",
        "ai_summary": "Walked in a park with a friend.",
        "analyzed_emotion": "Joy",
        "analyzed_keywords": ["friend", "park"],
        "prompt": "Walking in a park with a friend.",
    }
    monkeypatch.setattr(weekly_comic_quality, "gpt_num_tokens", lambda *_: 1)
    monkeypatch.setattr(
        weekly_comic_quality,
        "client",
        SimpleNamespace(responses=SimpleNamespace(parse=lambda **_: SimpleNamespace(
            output_parsed=weekly_comic_quality.WeeklyPromptFactReview(panels=[
                weekly_comic_quality.WeeklyPromptFactVerdict(
                    panel_number=1, verdict="PASS",
                    supported_evidence=["친구와 공원에서 산책했다."],
                    summary_evidence=["Walked in a park with a friend."],
                ),
            ])
        ))),
    )

    verdict = weekly_comic_quality.verify_weekly_panel_prompts([candidate])[0]

    assert verdict.verdict == "PASS"


def test_quality_gate_requires_all_mandatory_checks_and_score() -> None:
    review = WeeklyComicQualityReview(
        ratio_10_7=True,
        exactly_four_panels=True,
        layout_2x2=True,
        equal_panel_sizes=True,
        clear_panel_borders=True,
        theme_consistent=True,
        protagonist_consistent=True,
        emotion_and_keywords_match=True,
        visible_text_or_dates=False,
        speech_bubbles=False,
        unsupported_elements=False,
        score=70,
    )
    assert review.passed
    assert not review.model_copy(update={"score": 69}).passed
    assert not review.model_copy(update={"unsupported_elements": True}).passed


def test_quality_gate_keeps_material_style_identity_and_story_checks() -> None:
    review = WeeklyComicQualityReview(
        ratio_10_7=True,
        exactly_four_panels=True,
        layout_2x2=True,
        equal_panel_sizes=True,
        clear_panel_borders=True,
        theme_consistent=True,
        protagonist_consistent=True,
        emotion_and_keywords_match=True,
        visible_text_or_dates=False,
        speech_bubbles=False,
        unsupported_elements=False,
        score=70,
    )

    # Minor variations are instructed to be reported as consistent by the auditor.
    assert review.passed
    assert not review.model_copy(update={"theme_consistent": False}).passed
    assert not review.model_copy(update={"protagonist_consistent": False}).passed
    assert not review.model_copy(update={"emotion_and_keywords_match": False}).passed
    assert not review.model_copy(update={"unsupported_elements": True, "score": 100}).passed
    assert not review.model_copy(update={"equal_panel_sizes": False, "score": 100}).passed


def test_image_api_retries_transient_error_and_counts_retry(monkeypatch: pytest.MonkeyPatch) -> None:
    output = BytesIO()
    Image.new("RGB", (20, 14), "white").save(output, format="PNG")
    payload = {"result": {"image": base64.b64encode(output.getvalue()).decode("ascii")}}
    calls = iter([
        theme_image_generator.ThemeGenerationError("temporary", retryable=True),
        payload,
    ])
    def fake_post(*_args, **_kwargs):
        result = next(calls)
        if isinstance(result, Exception):
            raise result
        return result

    monkeypatch.setattr(theme_image_generator, "_post_model", fake_post)
    monkeypatch.setattr(theme_image_generator.time, "sleep", lambda _delay: None)

    generated = theme_image_generator.generate_image_with_retries("prompt")

    assert generated.api_retries == 1
    assert generated.image_data_uri.startswith("data:image/png;base64,")


def test_weekly_image_validation_preserves_original_png_bytes_and_ratio() -> None:
    output = BytesIO()
    Image.new("RGB", (1280, 896), "white").save(output, format="PNG")
    encoded = base64.b64encode(output.getvalue()).decode("ascii")
    data_uri = f"data:image/png;base64,{encoded}"

    from backend.app.services.weekly_comic_image import normalize_weekly_comic_image

    assert normalize_weekly_comic_image(data_uri) == data_uri


def test_image_api_reports_retry_count_when_all_attempts_fail(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        theme_image_generator,
        "_post_model",
        lambda *args, **kwargs: (_ for _ in ()).throw(
            theme_image_generator.ThemeGenerationError("temporary", retryable=True)
        ),
    )
    monkeypatch.setattr(theme_image_generator.time, "sleep", lambda _delay: None)

    with pytest.raises(theme_image_generator.ThemeGenerationError) as error:
        theme_image_generator.generate_image_with_retries("prompt")

    assert error.value.api_retries == 2


def test_quality_review_sends_image_and_expected_json(monkeypatch: pytest.MonkeyPatch) -> None:
    review = WeeklyComicQualityReview(
        ratio_10_7=True,
        exactly_four_panels=True,
        layout_2x2=True,
        equal_panel_sizes=True,
        clear_panel_borders=True,
        theme_consistent=True,
        protagonist_consistent=True,
        emotion_and_keywords_match=True,
        visible_text_or_dates=False,
        speech_bubbles=False,
        unsupported_elements=False,
        score=88,
    )
    captured = {}

    def fake_parse(**kwargs):
        captured.update(kwargs)
        return SimpleNamespace(output_parsed=review)

    monkeypatch.setattr(
        weekly_comic_quality,
        "client",
        SimpleNamespace(responses=SimpleNamespace(parse=fake_parse)),
    )

    result = weekly_comic_quality.review_weekly_comic_image(
        "data:image/jpeg;base64,ZmFrZQ==",
        _analysis(),
        "expected prompt",
    )

    assert result.passed
    content = captured["input"][0]["content"]
    assert any(item["type"] == "input_image" for item in content)
    assert "expected prompt" in content[0]["text"]
    assert "Allow ordinary background details" in captured["instructions"]
    assert "only if an unsupported event or person becomes central" in captured["instructions"]
    assert "do not require every keyword" in captured["instructions"]
    assert "keep that gender presentation stable across all panels" in captured["instructions"]
