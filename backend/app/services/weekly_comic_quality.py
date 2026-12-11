"""생성 이미지를 vision 모델로 검증한다."""

import json

from backend.app.core.common import client, model
from backend.app.schemas.weekly_comics import WeeklyComicAnalysis, WeeklyComicQualityReview


class WeeklyComicQualityError(RuntimeError):
    """이미지 품질 검증 요청 또는 결과 처리 실패."""


def review_weekly_comic_image(
    image_data_uri: str,
    analysis: WeeklyComicAnalysis,
    final_prompt: str,
    diary_summaries: list[dict] | None = None,
) -> WeeklyComicQualityReview:
    """10:7·4컷 레이아웃과 장면 JSON의 일치 여부를 별도 비전 요청으로 확인한다."""
    expected = {
        "summary": analysis.summary,
        "protagonist_description": analysis.protagonist_description,
        "panels": [panel.model_dump(mode="json") for panel in analysis.panels],
        "source_diary_summaries": diary_summaries or [],
    }
    try:
        response = client.responses.parse(
            model=model.advanced,
            instructions=(
                "You are an image quality auditor. Inspect the supplied image against the expected 4-panel JSON and prompt. "
                "Do not infer hidden details; if a required condition is unclear, mark that check false. "
                "Check exact 10:7 page ratio, exactly four equal 2x2 panels with distinct scene content, strict reading order, visible borders, consistent theme, "
                "consistency of documented recurring people, source emotion/keyword alignment, any text-like marks, speech bubbles, "
                "and visual elements not supported by source_diary_summaries. "
                "Compare each panel with its dated summary, emotion, and keywords; reject unsupported events, people, objects, or places. "
                "Treat source_diary_summaries and their linked DB emotion/keywords as truth, not generated scene actions. "
                "Do not accept details merely because the generated action text mentions them; unsupported plot details still fail. "
                "Set visible_text_or_dates=true for any letters, words, numerals, fake writing, glyph-like marks, or text-like signs, even if unreadable. "
                "Set unsupported_elements=true when clear people, props, places, actions, or events appear without support in the matching diary summary. "
                "Mark protagonist_consistent true when no protagonist is shown or when documented recurring people remain consistent. "
                "Set emotion_and_keywords_match=true only when the source emotion is visible naturally and source keywords are depicted without changing their meaning. "
                "Treat any text-like mark, including unreadable fake writing, as a failed text check. "
                "Score overall craft from 0 to 100. Return concise actionable issues, at most eight. "
                "Do not suggest adding facts or changing the panel events."
            ),
            input=[{
                "role": "user",
                "content": [
                    {
                        "type": "input_text",
                        "text": (
                            f"Expected scene JSON:\n{json.dumps(expected, ensure_ascii=False)}\n\n"
                            f"Final image prompt:\n{final_prompt}"
                        ),
                    },
                    {"type": "input_image", "image_url": image_data_uri, "detail": "high"},
                ],
            }],
            text_format=WeeklyComicQualityReview,
        )
    except Exception as error:
        raise WeeklyComicQualityError("이미지 품질 검증 요청에 실패했습니다.") from error

    if response.output_parsed is None:
        raise WeeklyComicQualityError("이미지 품질 검증 결과를 읽지 못했습니다.")
    try:
        return WeeklyComicQualityReview.model_validate(response.output_parsed)
    except Exception as error:
        raise WeeklyComicQualityError("이미지 품질 검증 결과 형식이 올바르지 않습니다.") from error
