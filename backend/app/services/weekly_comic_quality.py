"""생성 이미지를 vision 모델로 검증한다."""

import json
from typing import Literal

from pydantic import BaseModel, Field

from backend.app.core.common import client, gpt_num_tokens, model
from backend.app.schemas.weekly_comics import (
    WeeklyComicAnalysis, WeeklyComicAnalysisPanel, WeeklyComicPanelReview, WeeklyComicQualityReview,
)


class WeeklyComicQualityError(RuntimeError):
    """이미지 품질 검증 요청 또는 결과 처리 실패."""


class WeeklyPromptFactVerdict(BaseModel):
    panel_number: int = Field(ge=1, le=4)
    verdict: Literal["PASS", "FIX", "FAIL"]
    supported_evidence: list[str] = Field(default_factory=list, max_length=5)
    summary_evidence: list[str] = Field(default_factory=list, max_length=5)
    corrected_action: str | None = Field(default=None, max_length=220)
    issue: str | None = Field(default=None, max_length=220)


class WeeklyPromptFactReview(BaseModel):
    panels: list[WeeklyPromptFactVerdict] = Field(min_length=1, max_length=4)


def verify_weekly_panel_prompts(candidates: list[dict]) -> list[WeeklyPromptFactVerdict]:
    """Compare each image prompt with its exact diary source before paid image generation."""
    sources_by_id = {}
    panels = []
    for candidate in candidates:
        source_id = candidate.get("source_diary_id") or candidate["diary_date"]
        sources_by_id.setdefault(source_id, {
            "source_diary_id": source_id,
            "original_text": candidate["original_text"],
            "ai_summary": candidate.get("ai_summary", ""),
            "analyzed_emotion": candidate.get("analyzed_emotion", "Not specified"),
            "analyzed_keywords": candidate.get("analyzed_keywords", []),
        })
        panels.append({
            "panel_number": candidate["panel_number"],
            "diary_date": candidate["diary_date"],
            "source_diary_id": source_id,
            "prompt": candidate["prompt"],
            "trusted_protagonist_profile": candidate.get("trusted_protagonist_profile", ""),
        })
    payload = json.dumps(
        {"sources": list(sources_by_id.values()), "panels": panels},
        ensure_ascii=False, separators=(",", ":"),
    )
    try:
        token_count = gpt_num_tokens(payload, model.basic)
    except Exception:
        token_count = len(payload.encode("utf-8")) // 2
    if token_count > 16_000:
        raise WeeklyComicQualityError("일기 원문과 프롬프트 검증 입력이 허용 길이를 넘었습니다.")
    try:
        response = client.responses.parse(
            model=model.advanced,
            instructions=(
                "Audit each prompt against the ai_summary and original_text for its source_diary_id. "
                "The scene must depict the event selected from ai_summary; original_text must corroborate every depicted fact. "
                "Do not mine unrelated details from original_text or combine facts from separate diary entries. "
                "trusted_protagonist_profile is verified user-profile metadata, not a diary claim. Accept the stated author age/gender "
                "without requiring diary evidence, and do not reject a prompt because those profile details are absent from the diary. "
                "When the summary conflicts with original_text, omit the disputed fact. Emotion and keywords are secondary cues only. "
                "Check people, relationships, actions, objects, places, events, causes, time and emotions. "
                "Return PASS only when the scene is supported and complete. Return FIX with a concise corrected_action if the prompt "
                "can be repaired using confirmed facts only. Return FAIL if evidence is absent, ambiguous, or the scene cannot be grounded. "
                "Do not treat keywords, theme style, or trusted profile metadata as diary evidence. For PASS or FIX, quote at least one "
                "verbatim contiguous original_text excerpt in supported_evidence. summary_evidence is optional; compare its meaning, "
                "but do not require an exact quote from it. Keep panel numbers unchanged."
            ),
            input=payload,
            text_format=WeeklyPromptFactReview,
        )
    except Exception as error:
        raise WeeklyComicQualityError("이미지 생성 전 원문 사실 검증에 실패했습니다.") from error
    if response.output_parsed is None:
        raise WeeklyComicQualityError("이미지 생성 전 사실 검증 결과를 읽지 못했습니다.")
    try:
        review = WeeklyPromptFactReview.model_validate(response.output_parsed)
    except Exception as error:
        raise WeeklyComicQualityError("이미지 생성 전 사실 검증 결과 형식이 올바르지 않습니다.") from error
    expected_numbers = [item["panel_number"] for item in candidates]
    if [item.panel_number for item in review.panels] != expected_numbers:
        raise WeeklyComicQualityError("이미지 생성 전 사실 검증에서 패널 순서가 달라졌습니다.")
    source_by_number = {item["panel_number"]: item["original_text"] for item in candidates}
    for item in review.panels:
        if item.verdict == "FIX" and not item.corrected_action:
            item.verdict = "FAIL"
        raw_evidence_valid = bool(item.supported_evidence) and all(
            quote in source_by_number[item.panel_number] for quote in item.supported_evidence
        )
        if item.verdict in {"PASS", "FIX"} and not raw_evidence_valid:
            item.verdict = "FAIL"
            item.issue = "장면 근거 인용이 원문과 정확히 일치하지 않습니다."
    return review.panels


def review_weekly_comic_panel(
    image_data_uri: str,
    panel: WeeklyComicAnalysisPanel,
    expected_gender: str | None = None,
    diary_summary: str | None = None,
    diary_original_text: str | None = None,
) -> WeeklyComicPanelReview:
    """Compare the rendered panel directly with its selected summary and diary source."""
    try:
        response = client.responses.parse(
            model=model.advanced,
            instructions=(
                "Review the image itself against the selected ai_summary and original diary text. The ai_summary defines the event; "
                "the diary text corroborates it. Check whether the same people, core action, and important object are visibly represented. "
                "Do not approve merely because the picture matches the supplied scene plan. Also check whether an unrelated major event replaces it, "
                "whether visible text or speech/thought bubbles appear, "
                "and whether any person's head or body parts are visibly cut off. Allow harmless background objects. "
                "Do not fail on small artistic differences. The trusted user profile may specify the author's age and gender; "
                "these profile details do not need to appear in the diary. If a database gender is supplied, check only for a clear mismatch; "
                "otherwise set gender_matches=true."
            ),
            input=[{
                "role": "user",
                "content": [
                    {"type": "input_text", "text": (
                        "Selected scene plan: " + panel.model_dump_json()
                        + "\nSelected ai_summary: " + (diary_summary or "not provided")
                        + "\nCorroborating original diary: " + (diary_original_text or "not provided")
                        + "\nDatabase gender: " + (expected_gender or "not specified")
                    )},
                    {"type": "input_image", "image_url": image_data_uri, "detail": "high"},
                ],
            }],
            text_format=WeeklyComicPanelReview,
        )
    except Exception as error:
        raise WeeklyComicQualityError("패널 품질 확인 요청에 실패했습니다.") from error
    if response.output_parsed is None:
        raise WeeklyComicQualityError("패널 품질 확인 결과를 읽지 못했습니다.")
    return WeeklyComicPanelReview.model_validate(response.output_parsed)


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
