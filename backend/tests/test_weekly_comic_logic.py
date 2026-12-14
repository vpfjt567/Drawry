import base64
from datetime import date, timedelta
from types import SimpleNamespace

import pytest

from backend.app.core.errors import AppError
from backend.app.schemas.weekly_comics import (
    WeeklyComicAnalysis,
    WeeklyComicAnalysisPanel,
    WeeklyComicQualityReview,
)
from backend.app.services import weekly_comic_analyzer
from backend.app.services import theme_image_generator, weekly_comic_quality
from backend.app.services.weekly_comic_prompt import (
    build_weekly_comic_prompt,
    validate_weekly_comic_prompt,
)
from backend.app.services.weekly_comic_service import (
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
    assert "1 TOP-LEFT" in prompt
    assert "4 BOTTOM-RIGHT" in prompt
    assert "Style: Watercolor" in prompt
    assert "No writing, numbers, bubbles" in prompt
    assert "Show only the diary's documented park visit" in prompt
    assert "Apply the selected theme identically across all four panels" in prompt
    assert "Style: Watercolor; Soft watercolor illustration" in prompt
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
        [{"date": date(2026, 12, 1), "ai_summary": "Ate breakfast.", "emotion": "Calm"}],
        profile,
    )
    prompt = build_weekly_comic_prompt(result, "Watercolor", "Soft watercolor")

    assert expected_phrase in result.protagonist_description
    assert "in every panel" in result.protagonist_description
    assert prompt.count("Apply the selected theme identically across all four panels") == 1


@pytest.mark.parametrize("length", [2047, 2048])
def test_prompt_length_boundary_accepts_up_to_2048(length: int) -> None:
    assert validate_weekly_comic_prompt("a" * length) == length


def test_prompt_length_boundary_rejects_2049() -> None:
    with pytest.raises(ValueError, match="2,048"):
        validate_weekly_comic_prompt("a" * 2049)


def test_long_theme_style_is_compacted_without_cutting_scene_facts() -> None:
    style = "Crayon paper texture; " + "soft decorative flourishes " * 200
    prompt = build_weekly_comic_prompt(_analysis(), "Crayon", style)

    assert len(prompt) <= 2048
    assert "Crayon paper texture" in prompt
    assert "Show only the diary's documented park visit" in prompt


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


def test_sparse_week_expands_one_diary_to_four_panels_without_new_events(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(weekly_comic_analyzer.settings, "use_mock_llm", True)
    start = date(2026, 11, 30)
    rows = [{
        "date": start,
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
    assert "party" not in prompt.lower()
    assert all(panel.emotion == "Joy" and panel.emotion_intensity == 4 for panel in result.panels)
    assert all(panel.keywords == ["ice cream", "Hyungsung"] for panel in result.panels)


def test_scene_json_is_grounded_to_source_analysis() -> None:
    sources = [
        {"date": f"2026-12-0{index}", "dates": [f"2026-12-0{index}"], "diary_summaries": [
            {"date": f"2026-12-0{index}", "summary": f"documented scene {index}", "emotion": f"Emotion {index}", "emotion_rate": index, "keywords": [f"keyword {index}"]}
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
    assert [panel.emotion for panel in grounded.panels] == ["Emotion 1", "Emotion 2", "Emotion 3", "Emotion 4"]
    assert [panel.keywords for panel in grounded.panels] == [["keyword 1"], ["keyword 2"], ["keyword 3"], ["keyword 4"]]
    assert all(panel.characters == [] for panel in grounded.panels)
    assert all(panel.location == "unspecified" for panel in grounded.panels)
    assert all("새로운 사건" not in panel.action for panel in grounded.panels)
    assert "새로운 사건" not in grounded.summary
    assert "gender" not in grounded.protagonist_description.lower()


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
    payload = {"result": {"image": base64.b64encode(b"mock-image").decode("ascii")}}
    calls = iter([
        theme_image_generator.ThemeGenerationError("temporary", retryable=True),
        payload,
    ])
    monkeypatch.setattr(theme_image_generator, "_post_model", lambda *args, **kwargs: next(calls))
    monkeypatch.setattr(theme_image_generator.time, "sleep", lambda _delay: None)

    generated = theme_image_generator.generate_image_with_retries("prompt")

    assert generated.api_retries == 1
    assert generated.image_data_uri.startswith("data:image/jpeg;base64,")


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
