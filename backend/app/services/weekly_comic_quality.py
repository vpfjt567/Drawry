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
                "Check exact 10:7 ratio, exactly four equal 2x2 panels, clear borders, legible-text/date absence, and no speech bubbles strictly. "
                "These structural checks must be true for a pass. "
                "For story matching, compare each panel with the matching dated source summary, not merely the generated action text. "
                "Judge the core recorded event, main action, named central people, and essential target/place when specified. "
                "Set unsupported_elements=true only if an unsupported event or person becomes central, replaces the diary event, "
                "changes its meaning, omits an essential action/target, or makes the story confusing. "
                "Allow ordinary background details, harmless props, and peripheral people when they do not change or obscure the event. "
                "Set emotion_and_keywords_match=true when the overall emotional direction is compatible; do not require every keyword "
                "or an exact facial expression, pose, or color. Set it false only for a clearly opposite or unrelated mood. "
                "Theme consistency is page-level: tolerate modest panel-to-panel color and rendering differences, fail only for a visibly mixed style. "
                "For protagonist consistency, tolerate small face, hair, clothing, or body-detail changes; fail only when a recurring person "
                "clearly changes identity or an undocumented person is depicted as the diary's protagonist. If identity/appearance is unspecified, "
                "do not guess or penalize it. If the expected protagonist description specifies male- or female-presenting, keep that gender "
                "presentation stable across all panels; fail a clear sudden change, without inferring gender from appearance alone. "
                "Score structure and core-event fidelity most heavily; do not lower the score for harmless details. "
                "Set visible_text_or_dates=true for visible lettering, numbers, or dates. Return concise issues about material defects only, at most eight. "
                "Do not suggest adding facts or changing the panel events."
            ),
            input=[{
                "role": "user",
                "content": [
                    {
                        "type": "input_text",
                        "text": (
                            f"Expected scene JSON:\r\n{json.dumps(expected, ensure_ascii=False)}\r\n\r\n"
                            f"Final image prompt:\r\n{final_prompt}"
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
