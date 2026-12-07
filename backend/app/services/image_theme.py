"""고정 재료 프롬프트 조회와 이미지 프롬프트 구성을 담당한다."""


MATERIAL_PROMPTS = {
    "크레파스": (
        """Create a cheerful, childlike illustration using traditional wax crayons. Use rough, irregular outlines and simple rounded shapes. Show thick, grainy wax strokes, overlapping scribbles, uneven coloring, and small white gaps where the paper shows through. Use bright, playful colors and an imperfect handmade children's drawing aesthetic. Avoid smooth digital coloring."""
    ),

    "수채화": (
        """Create a delicate watercolor painting. Use transparent, fluid color washes with soft bleeding edges, natural pigment diffusion, and subtle color blooms. Let colors flow and blend into each other, with light, airy layers and large areas of untouched white paper. Avoid visible crayon strokes, sharp outlines, and opaque coloring."""
    ),

    "색연필": (
        """Create a detailed colored pencil illustration. Use fine, sharp, directional pencil lines with visible hatching and crosshatching. Build color through many thin, precise layers, creating controlled shading and delicate details. Preserve the dry, slightly grainy pencil marks on paper. Avoid broad smudges and thick paint strokes."""
    ),

    "파스텔": (
        """Create a soft pastel illustration. Use broad, powdery pigment marks with a velvety matte finish. Blend colors through smudging and rubbing, creating hazy transitions, soft edges, and visible pastel dust. Emphasize dreamy, blurred color areas rather than precise outlines or fine strokes. Avoid glossy surfaces and sharp digital details."""
    ),

    "유화": (
        """Create a traditional oil painting. Use thick, opaque layers of rich paint with bold, expressive brushstrokes and raised impasto texture. Show visible brush marks, palette knife strokes, strong color contrasts, and dimensional layers of paint. Create a richly textured canvas surface. Avoid thin transparent washes and powdery textures."""
    ),
}


MATERIALS = tuple(MATERIAL_PROMPTS)
MAX_IMAGE_PROMPT_LENGTH = 2048
DEFAULT_COMPOSITION = """Use a square composition (1:1 aspect ratio).
Keep the diary writer and the described action as the main focus.
Keep important scene objects and relevant background details visible.
Do not add people, text, letters, captions, or watermarks.
Preserve the scene details already present in the scene prompt."""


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
