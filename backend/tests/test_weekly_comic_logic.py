from datetime import date

import pytest

from backend.app.core.errors import AppError
from backend.app.schemas.weekly_comics import WeeklyComicAnalysis, WeeklyComicAnalysisPanel
from backend.app.services import weekly_comic_analyzer
from backend.app.services.weekly_comic_prompt import build_weekly_comic_prompt
from backend.app.services.weekly_comic_service import default_week, week_bounds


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


def test_prompt_has_square_four_panel_composition_and_database_theme() -> None:
    analysis = WeeklyComicAnalysis(
        summary="평온한 한 주였습니다.",
        panels=[
            WeeklyComicAnalysisPanel(event_date=date(2026, 12, 1), scene=f"Recorded scene {i}")
            for i in range(4)
        ],
    )
    prompt = build_weekly_comic_prompt(analysis, "수채화", "Soft watercolor illustration")
    assert "THEME: 수채화" in prompt
    assert "2-by-2 grid" in prompt
    assert all(f"Panel {i}:" in prompt for i in range(1, 5))


def test_mock_analysis_returns_four_panels(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(weekly_comic_analyzer.settings, "use_mock_llm", True)
    result = weekly_comic_analyzer.analyze_weekly_diaries(
        [{"date": date(2026, 12, 1), "title": "산책", "content": "공원을 걸었다."}]
    )
    assert len(result.panels) == 4
    assert result.panels[0].event_date == date(2026, 12, 1)
