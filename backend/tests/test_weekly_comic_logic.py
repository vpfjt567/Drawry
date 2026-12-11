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
from backend.app.services.weekly_comic_prompt import build_weekly_comic_prompt
from backend.app.services.weekly_comic_service import default_week, week_bounds


def _panel(index: int, *, keywords: list[str] | None = None) -> WeeklyComicAnalysisPanel:
    return WeeklyComicAnalysisPanel(
        panel_number=index,
        event_date=date(2026, 12, index),
        emotion="기쁨",
        emotion_intensity=3,
        keywords=keywords or ["공원"],
        characters=["diary_author_avatar"],
        location="unspecified",
        action="Symbolically depict only these analyzed keywords: 공원.",
        mood="기쁨 at intensity 3/5",
    )


def _analysis() -> WeeklyComicAnalysis:
    return WeeklyComicAnalysis(
        summary="기쁨에서 평온함으로 이어지는 한 주",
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
    prompt = build_weekly_comic_prompt(_analysis(), "수채화", "Soft watercolor illustration")
    assert "10:7" in prompt
    assert "four equal panels, 2x2" in prompt
    assert "1 TOP-LEFT" in prompt
    assert "4 BOTTOM-RIGHT" in prompt
    assert "Style: 수채화" in prompt
    assert "No text, dates" in prompt
    assert "draw: Symbolically depict only these analyzed keywords" in prompt
    assert "mood=" not in prompt and "characters=" not in prompt and "location=" not in prompt
    assert len(prompt) <= 2048


def test_analysis_uses_only_dates_emotions_rates_and_keywords(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(weekly_comic_analyzer.settings, "use_mock_llm", True)
    start = date(2026, 11, 30)
    rows = [
        {
            "date": start + timedelta(days=index),
            "emotion": "기쁨" if index < 4 else "평온",
            "emotion_rate": 2 + index % 3,
            "keywords": [f"키워드{index}"],
            # These unapproved fields must not flow into the scene JSON or image prompt.
            "title": "비공개 제목",
            "content": "비공개 일기 원문",
            "daily_summary": "비공개 일기 요약",
        }
        for index in range(7)
    ]

    result = weekly_comic_analyzer.analyze_weekly_diaries(rows)
    prompt = build_weekly_comic_prompt(result, "수채화", "Soft watercolor")

    assert len(result.panels) == 4
    assert [panel.panel_number for panel in result.panels] == [1, 2, 3, 4]
    assert [panel.event_date for panel in result.panels] == [start, start + timedelta(days=1), start + timedelta(days=3), start + timedelta(days=5)]
    assert all(f"키워드{index}" in prompt for index in range(7))
    assert "비공개" not in prompt
    assert all(panel.characters == ["diary_author_avatar"] for panel in result.panels)


def test_scene_json_is_grounded_to_source_analysis() -> None:
    sources = [
        {"date": "2026-12-01", "dates": ["2026-12-01"], "emotion": "기쁨", "emotion_intensity": 4, "keywords": ["공원"]},
        {"date": "2026-12-02", "dates": ["2026-12-02"], "emotion": "평온", "emotion_intensity": 2, "keywords": ["책"]},
        {"date": "2026-12-03", "dates": ["2026-12-03"], "emotion": "기대", "emotion_intensity": 3, "keywords": ["바다"]},
        {"date": "2026-12-04", "dates": ["2026-12-04"], "emotion": "편안", "emotion_intensity": 3, "keywords": ["음악"]},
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
            )
            for index in range(1, 5)
        ],
    )

    grounded = weekly_comic_analyzer._validate_and_ground_analysis(hallucinated, sources)

    assert [panel.event_date for panel in grounded.panels] == [date(2026, 12, index) for index in range(1, 5)]
    assert [panel.emotion for panel in grounded.panels] == ["기쁨", "평온", "기대", "편안"]
    assert [panel.keywords for panel in grounded.panels] == [["공원"], ["책"], ["바다"], ["음악"]]
    assert all(panel.characters == ["diary_author_avatar"] for panel in grounded.panels)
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
