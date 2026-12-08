"""고정 재료 프롬프트 조회와 이미지 프롬프트 구성을 담당한다."""


MATERIAL_PROMPTS = {
    "크레파스": (
"""
- Authentic children's wax crayon drawing, made with thick, blunt wax crayons on paper.
- Broad, chunky, waxy strokes with heavy pressure, creating thick and uneven blocks of color.
- Thick, rough, imperfect outlines with visible crayon smudges and irregular edges.
- Messy overlapping scribbles and bold, loosely filled areas, with wax pigment visibly layered on paper.
- Strong opaque crayon marks with uneven coverage, occasional white gaps and rough wax residue.
- Avoid colored pencil strokes, fine hatching, thin lines, delicate details, watercolor and smooth digital painting.
"""
    ),

    "수채화": ("""
            - Soft picture-book illustration with watercolor and opaque gouache textures.
    - Matte, layered paint with subtle paper grain and visible brush strokes.
    - Muted pastel palette of sage green, dusty blue, peach, pale yellow, and cream.
    - Delicate, thin dark-brown outlines and simple facial features with rosy cheeks.
    - Softly blurred background with the main subject clearly emphasized.
    - Gentle, dreamy, nostalgic mood with warm natural lighting.
    - Avoid harsh outlines, strong contrast, glossy effects, and 3D rendering.
    """

    ),

    "색연필": (
        
"""    - Realistic hand-drawn illustration using colored pencils on textured paper.
    - Fine, delicate, overlapping pencil strokes with subtle crosshatching.
    - Visible pencil grain and natural paper texture.
    - Precise outlines with soft layered shading and gradual color transitions.
    - Detailed rendering of facial features, hair, clothing, and objects.
    - Soft, muted, harmonious colors with natural depth and lighting.
    - Refined, detailed, realistic colored pencil drawing.
    - Avoid watercolor effects, thick paint strokes, and smooth digital rendering."""

    ),

    "파스텔": (
        
"""- Soft, realistic pastel illustration on textured paper.
    - Dry, powdery, matte texture with visible pastel dust and pigment grain.
    - Broad, soft strokes with gently smudged edges.
    - Visible powdery grain across all colored areas.
    - Soft, muted, harmonious colors with natural shading and depth.
    - Refined hand-drawn appearance with subtle paper texture.
    - Avoid waxy marks, pencil hatching, transparent washes, and thick paint buildup."""

    ),

    "유화": (
        """    - Realistic oil painting with richly layered, opaque pigments on canvas.
    - Bold, raised impasto brushstrokes with visible, sculptural bristle marks.
    - Thick paint texture that catches light across the surface.
    - Textured strokes that build forms, depth, and natural shadows.
    - Rich, harmonious colors with subtle variations in tone.
    - Refined, realistic hand-painted appearance with visible canvas texture.
    - Avoid powdery pastel, waxy marks, pencil lines, and transparent watercolor washes."""
    ),
}


MATERIALS = tuple(MATERIAL_PROMPTS)
MAX_IMAGE_PROMPT_LENGTH = 2048
DEFAULT_COMPOSITION = """Use a square composition (1:1 aspect ratio).
Choose an illustration-friendly viewpoint and framing that best fit the described scene, actions, and number of people.
Make the diary writer and the main action the primary visual focus.
Arrange people and objects naturally with clear spacing and balanced proportions.
Keep important subjects fully visible, avoiding unintended cropping of faces, hands, and body parts.
Show enough background details to clearly establish the described setting without distracting from the main subject.
Preserve the exact number of people, objects, actions, and scene details described in the diary.
Do not invent or add unmentioned people, objects, actions, or background elements.
Do not include text, letters, captions, or watermarks.
"""


def validate_material(material: str) -> str:
    if not isinstance(material, str) or material not in MATERIAL_PROMPTS:
        raise ValueError(f"지원하지 않는 그림 재료입니다: {material}")
    return material


def build_image_prompt(scene_prompt: str, material: str) -> str:
    selected_material = validate_material(material)
    prompt = "\n\n".join(
    (
        "MATERIAL STYLE:\n" + MATERIAL_PROMPTS[selected_material],
        "DIARY SCENE:\n" + scene_prompt.strip(),
        "COMPOSITION RULES:\n" + DEFAULT_COMPOSITION,
    )
)
    if len(prompt) > MAX_IMAGE_PROMPT_LENGTH:
        raise ValueError(
            f"장면과 재료 프롬프트를 합친 길이가 {MAX_IMAGE_PROMPT_LENGTH}자를 초과했습니다. "
            "일기 내용을 간결하게 줄여 주세요."
        )
    return prompt


def build_diary_image_prompt(
    summary: str,
    scene_prompt: str,
    theme_name: str,
    theme_style: str,
) -> str:
    """일기 요약·대표 장면·DB 테마 설명을 결합한 일기용 이미지 프롬프트."""
    summary = summary.strip()
    scene_prompt = scene_prompt.strip()
    theme_name = theme_name.strip()
    theme_style = theme_style.strip()
    if not summary or not scene_prompt or not theme_name or not theme_style:
        raise ValueError("일기 요약, 장면, 테마 설명이 모두 필요합니다.")

    # DB 테마 설명을 우선 사용하고, 알려진 재료는 기존 상세 스타일 지침으로 보강한다.
    style_parts = [theme_style]
    # if theme_name in MATERIAL_PROMPTS:
    #     style_parts.append(MATERIAL_PROMPTS[theme_name].strip())
    prompt = "\n\n".join(
        (
            f"SELECTED THEME: {theme_name}\nTHEME STYLE:\n" + "\n".join(style_parts),
            "DIARY SUMMARY:\n" + summary,
            "VISUAL SCENE:\n" + scene_prompt,
            "COMPOSITION RULES:\n" + DEFAULT_COMPOSITION,
        )
    )
    if len(prompt) > MAX_IMAGE_PROMPT_LENGTH:
        raise ValueError(
            f"요약·장면·테마를 합친 이미지 프롬프트가 {MAX_IMAGE_PROMPT_LENGTH}자를 초과했습니다. "
            "일기 내용을 간결하게 줄여 주세요."
        )
    return prompt


def apply_image_theme(image_prompt: str, theme: str | None) -> str:
    """기존 일기 분석 API의 선택 재료를 최종 프롬프트에 반영한다."""
    if theme is None:
        return image_prompt
    return build_image_prompt(image_prompt, theme)
