"""고정 재료 프롬프트 조회와 이미지 프롬프트 구성을 담당한다."""


MATERIAL_PROMPTS = {
    "크레파스": (
        """Create a cheerful, childlike illustration using traditional wax crayons. Use rough, irregular outlines and simple rounded shapes. Show thick, grainy wax strokes, overlapping scribbles, uneven coloring, and small white gaps where the paper shows through. Use bright, playful colors and an imperfect handmade children's drawing aesthetic. Avoid smooth digital coloring."""
    ),

    "수채화": (
        
"""Create a traditional hand-painted watercolor illustration. Use delicate transparent watercolor washes, layered pigments, and natural color bleeding. Combine softly blended backgrounds with detailed subjects, subtle sketch-like outlines, and expressive watercolor brushstrokes. Show visible watercolor paper texture, uneven pigment distribution, soft edges, and natural paint granulation. Build depth through multiple translucent layers while preserving the lightness and transparency of watercolor. Use gentle, harmonious colors and a refined picture-book illustration aesthetic. Avoid digital gradients, opaque paint, and flat coloring. The entire artwork must clearly resemble a detailed watercolor painting on real watercolor paper."""

    ),

    "색연필": (
        
"""Create a highly detailed, realistic illustration using colored pencils on textured paper. Build colors through fine, delicate, overlapping pencil strokes and subtle crosshatching. Use precise outlines, soft layered shading, and gradual color transitions to create realistic depth, light, and shadows. Carefully render facial features, hair, clothing, and objects with intricate details. Preserve visible pencil grain and natural paper texture. Use soft, muted, harmonious colors with a refined hand-drawn appearance. Avoid watercolor effects, thick paint strokes, and smooth digital rendering. The final artwork should resemble a carefully crafted, realistic colored pencil drawing."""

    ),

    "파스텔": (
        
"""Soft pastel illustration with a distinctly dry, powdery, matte surface. Build color with visible pastel dust, grainy pigment, broad soft strokes, and gently smudged edges on textured paper. Keep the powdery grain visible in every colored area. Avoid waxy marks, pencil hatching, transparent washes, and thick paint buildup. Use soft, muted, harmonious colors with a refined hand-drawn appearance. The final artwork should resemble a carefully crafted, realistic pastel drawing on textured paper."""

    ),

    "유화": (
        """Oil painting with opaque, richly layered pigments and bold, raised impasto brushstrokes. Keep the bristle marks visible, varied, and sculptural, with paint thickness catching the light across the surface. Build forms from textured strokes on canvas. Avoid powdery pastel, waxy marks, pencil lines, and transparent watercolor washes. Use rich, harmonious colors with a refined hand-painted appearance. The final artwork should resemble a carefully crafted, realistic oil painting on canvas."""
    ),
}


MATERIALS = tuple(MATERIAL_PROMPTS)
MAX_IMAGE_PROMPT_LENGTH = 2048
DEFAULT_COMPOSITION = """Use a square composition (1:1 aspect ratio).
Choose a natural camera angle and framing that best fit the described scene, actions, and number of people.
Make the diary writer and the main action the primary visual focus.
Arrange people and objects naturally with clear spacing and balanced proportions.
Keep important subjects fully visible, avoiding unintended cropping of faces, hands, and body parts.
Show enough background details to clearly establish the described setting without distracting from the main subject.
Preserve the exact number of people, objects, actions, and scene details described in the diary.
Do not invent or add unmentioned people, objects, actions, or background elements.
Do not include text, letters, captions, or watermarks."""


def validate_material(material: str) -> str:
    if not isinstance(material, str) or material not in MATERIAL_PROMPTS:
        raise ValueError(f"지원하지 않는 그림 재료입니다: {material}")
    return material


def build_image_prompt(scene_prompt: str, material: str) -> str:
    selected_material = validate_material(material)
    prompt = "\n\n".join(
        (
            "DIARY SCENE:\n" + scene_prompt.strip(),
            "COMPOSITION RULES:\n" + DEFAULT_COMPOSITION,
            "MATERIAL STYLE:\n" + MATERIAL_PROMPTS[selected_material],
        )
    )
    if len(prompt) > MAX_IMAGE_PROMPT_LENGTH:
        raise ValueError(
            f"장면과 재료 프롬프트를 합친 길이가 {MAX_IMAGE_PROMPT_LENGTH}자를 초과했습니다. "
            "일기 내용을 간결하게 줄여 주세요."
        )
    return prompt


def apply_image_theme(image_prompt: str, theme: str | None) -> str:
    """기존 일기 분석 API의 선택 재료를 최종 프롬프트에 반영한다."""
    if theme is None:
        return image_prompt
    return build_image_prompt(image_prompt, theme)
