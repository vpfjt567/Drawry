"""고정 재료 프롬프트 조회와 이미지 프롬프트 구성을 담당한다."""


MATERIAL_PROMPTS = {
    "크레파스": (
        """Draw in the style of a soft, delicate wax crayon and oil pastel drawing on off-white textured paper. Use thin, gentle, slightly wobbly outlines in dark brown crayon, drawn with light hand pressure. Fill shapes with layered diagonal hatching strokes, where individual crayon strokes stay visible and the paper grain shows through unevenly. Use a warm, muted pastel palette (peach, soft orange, cream, pale pink, light sky blue) with low to medium saturation. Fill the background with loose, light blue circular scribbles, leaving some areas blank. Add a few small, flat, simple doodle accents such as a heart or a star, colored in with crayon. Keep the overall mood soft, cozy, and sweet, like a careful hand-drawn crayon sketch in a sketchbook. Flat 2D look with no shading gradients, no digital smoothness, no vector lines, no airbrush, no glossy highlights, no 3D rendering."""
    ),

        "수채화": (
        """Create a soft, lyrical picture-book illustration painted with opaque gouache and watercolor, finished with colored pencil and soft pastel texture. Use matte, chalky, layered paint with visible dry-brush strokes and fine pencil-like grain, and a subtle paper texture showing through. Apply a muted, low-saturation pastel palette (sage green, olive, dusty lavender blue, peach, apricot orange, pale yellow, cream) with harmonious, slightly desaturated tones. Draw the main subject with delicate, thin, slightly broken outlines in soft dark brown, and render faces with gentle rosy blush on the cheeks and small, simple eyes. Keep the background loosely painted, softly blurred, and layered with overlapping shapes in subtly varied tones, while the main subject is the clearest and most detailed area. Scatter a few tiny glowing dots in pale yellow and pink as a dreamy accent. Keep the mood quiet, gentle, nostalgic, and fairytale-like, with warm natural light. Avoid hard black outlines, high contrast, heavy shading, glossy highlights, airbrushed gradients, vector flatness, and 3D rendering."""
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
