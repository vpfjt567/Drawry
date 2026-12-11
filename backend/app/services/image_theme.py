"""DB 테마 설명과 일기 분석 결과를 이미지 프롬프트로 구성한다."""

MAX_IMAGE_PROMPT_LENGTH = 2048
DEFAULT_COMPOSITION = """Use a square composition (1:1 aspect ratio).
Apply the selected theme only as a visual rendering style, such as its marks, texture, and color treatment.
Do not depict the theme's medium, tools, or materials as objects in the scene unless they are explicitly mentioned in the diary scene.
Choose an illustration-friendly viewpoint and framing that best fit the described scene, actions, and number of people.
Make the diary writer and the main action the primary visual focus.
Arrange people and objects naturally with clear spacing and balanced proportions.
Keep important subjects fully visible, avoiding unintended cropping of faces, hands, and body parts.
Show enough background details to clearly establish the described setting without distracting from the main subject.
Preserve the exact number of people, objects, actions, and scene details described in the diary.
Do not invent or add unmentioned people, objects, actions, or background elements.
Do not include text, letters, captions, or watermarks.
"""


def build_image_prompt(
    scene_prompt: str,
    theme_name: str | None = None,
    theme_style: str | None = None,
    summary: str | None = None,
) -> str:
    """DB에서 조회한 테마 스타일과 선택적인 요약을 장면 프롬프트에 적용한다."""
    scene_prompt = scene_prompt.strip()
    if not scene_prompt:
        raise ValueError("그림으로 만들 장면 설명이 비어 있습니다.")
    if (theme_name is None) != (theme_style is None):
        raise ValueError("테마 이름과 DB 스타일 설명을 함께 지정해야 합니다.")

    sections = []
    if theme_name is not None and theme_style is not None:
        clean_name = theme_name.strip()
        clean_style = theme_style.strip()
        if not clean_name or not clean_style:
            raise ValueError("선택한 테마의 DB 스타일 설명이 비어 있습니다.")
        sections.append(f"SELECTED THEME: {clean_name}\nTHEME STYLE:\n{clean_style}")
    if summary is not None:
        clean_summary = summary.strip()
        if not clean_summary:
            raise ValueError("일기 요약이 비어 있습니다.")
        sections.append("DIARY SUMMARY:\n" + clean_summary)
    sections.extend(("DIARY SCENE:\n" + scene_prompt, "COMPOSITION RULES:\n" + DEFAULT_COMPOSITION))

    prompt = "\n\n".join(sections)
    if len(prompt) > MAX_IMAGE_PROMPT_LENGTH:
        raise ValueError(
            f"요약·장면·테마를 합친 이미지 프롬프트가 {MAX_IMAGE_PROMPT_LENGTH}자를 초과했습니다. "
            "일기 내용을 간결하게 줄여 주세요."
        )
    return prompt


def build_diary_image_prompt(
    scene_prompt: str,
    theme_name: str,
    theme_style: str,
    age: int | None = None,
    gender: str | None = None,
) -> str:
    """일기 요약·대표 장면·DB 테마 설명을 결합한 일기용 이미지 프롬프트."""
    scene_prompt = scene_prompt.strip()
    theme_name = theme_name.strip()
    theme_style = theme_style.strip()
    if not scene_prompt or not theme_name or not theme_style:
        raise ValueError("장면과 테마 설명이 모두 필요합니다.")

    # # DB 테마 설명을 우선 사용하고, 알려진 재료는 기존 상세 스타일 지침으로 보강한다.
    style_parts = [theme_style]
    # if theme_name in MATERIAL_PROMPTS:
    #     style_parts.append(MATERIAL_PROMPTS[theme_name].strip())
    sections = []
    if age is not None or gender is not None:
        character = (
            "WRITER PROFILE (appearance only): Keep the diary's full scene, actions, and key objects. "
            "The central diary writer must visibly match"
        )
        if age is not None:
            character += f" an approximately {age}-year-old"
        if gender == "male":
            character += " male"
        elif gender == "female":
            character += " female"
        character += ". Apply this profile only to the writer's appearance; do not replace or omit the diary scene."
        sections.append(character)
    theme_section = (
        f"SELECTED THEME: {theme_name}\nTHEME STYLE (rendering only):\n"
        + "\n".join(style_parts)
        + "\nApply this as the image's rendering technique only. Do not show crayons, colored pencils, brushes, paint, or other art tools/materials as props unless the diary scene explicitly mentions them."
    )
    scene_section = "VISUAL SCENE:\n" + scene_prompt
    sections.extend((theme_section, scene_section))
    sections.append("COMPOSITION RULES:\n" + DEFAULT_COMPOSITION)
    prompt = "\n\n".join(sections)
    # Keep the actual scene intact wherever possible. If needed, shorten the
    # theme description and summary before shortening the analyzed scene.
    if len(prompt) > MAX_IMAGE_PROMPT_LENGTH:
        parts = [
            (theme_section, len("THEME STYLE:\n"), 120),
            (scene_section, len("VISUAL SCENE:\n"), 180),
        ]
        for original, prefix_length, minimum_text_length in parts:
            excess = len(prompt) - MAX_IMAGE_PROMPT_LENGTH
            if excess <= 0:
                break
            text_length = len(original) - prefix_length
            shorten_by = min(excess, max(0, text_length - minimum_text_length))
            if shorten_by:
                shortened = original[: len(original) - shorten_by - 1].rstrip() + "…"
                sections[sections.index(original)] = shortened
                prompt = "\n\n".join(sections)
    if len(prompt) > MAX_IMAGE_PROMPT_LENGTH:
        raise ValueError(
            f"이미지 프롬프트가 {MAX_IMAGE_PROMPT_LENGTH}자를 초과했습니다. "
            "테마 설명이나 그림 지침을 줄여 주세요."
        )
    return prompt


def apply_image_theme(image_prompt: str, theme: str | None) -> str:
    """기존 일기 분석 API의 선택 재료를 최종 프롬프트에 반영한다."""
    if theme is None:
        return image_prompt
    return build_image_prompt(image_prompt, theme)

