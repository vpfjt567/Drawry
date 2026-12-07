"""그림 재료 프롬프트 기능의 표준 라이브러리 기반 회귀 테스트."""

import base64
import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from pydantic import ValidationError

from backend.app.api import diary, theme
from backend.app.services.image_theme import (
    DEFAULT_COMPOSITION,
    MATERIAL_PROMPTS,
    MATERIALS,
    MAX_IMAGE_PROMPT_LENGTH,
    build_image_prompt,
)
from backend.app.services.theme_image_generator import generate_image


class MaterialPromptTests(unittest.TestCase):
    def test_each_material_uses_its_own_fixed_prompt(self):
        for material in MATERIALS:
            with self.subTest(material=material):
                prompt = build_image_prompt("The diary writer eats carrot cake in a cafe.", material)
                self.assertIn("MATERIAL STYLE:\n" + MATERIAL_PROMPTS[material], prompt)
                self.assertEqual(prompt.count("MATERIAL STYLE:"), 1)
                for other_material in MATERIALS:
                    if other_material != material:
                        self.assertNotIn(MATERIAL_PROMPTS[other_material], prompt)

    def test_image_prompt_has_only_the_three_required_sections(self):
        prompt = build_image_prompt("A faithful scene from the diary.", "유화")
        self.assertTrue(prompt.startswith("DIARY SCENE:\nA faithful scene from the diary."))
        self.assertIn("COMPOSITION RULES:\n" + DEFAULT_COMPOSITION, prompt)
        self.assertIn("MATERIAL STYLE:\n" + MATERIAL_PROMPTS["유화"], prompt)
        self.assertNotIn("Selected style keywords", prompt)

    def test_oversized_prompt_is_rejected(self):
        with self.assertRaises(ValueError):
            build_image_prompt("x" * MAX_IMAGE_PROMPT_LENGTH, "파스텔")


class MaterialApiTests(unittest.TestCase):
    def test_options_api_exposes_exactly_the_five_materials(self):
        options = theme.get_theme_options()
        self.assertEqual(
            list(options["materials"]),
            ["크레파스", "수채화", "색연필", "파스텔", "유화"],
        )
        self.assertEqual(set(options), {"materials"})

    def test_missing_or_unknown_material_is_rejected_before_generation(self):
        with patch.object(theme, "generate_image") as image_generator:
            with self.assertRaises(ValidationError):
                theme.ThemeImageRequest.model_validate({"content": "카페에서 케이크를 먹었다."})
            with self.assertRaises(ValidationError):
                theme.ThemeImageRequest.model_validate(
                    {"content": "카페에서 케이크를 먹었다.", "material": "웹툰"}
                )
            image_generator.assert_not_called()

    def test_diary_analyze_theme_contract_no_longer_accepts_webtoon(self):
        for material in MATERIALS:
            with self.subTest(material=material):
                request = diary.DiaryRequest(content="일기", theme=material)
                self.assertEqual(request.theme, material)
        with self.assertRaises(ValidationError):
            diary.DiaryRequest.model_validate({"content": "일기", "theme": "웹툰"})

    def test_scene_analysis_is_preserved_and_fixed_material_prompt_reaches_image_api(self):
        analysis = SimpleNamespace(
            image_prompt="Diary scene: the writer eats carrot cake in a cafe.",
            emotion="기쁨",
            emotion_rate=3,
            ai_summaries="카페에서 당근 케이크를 먹었다.",
            ai_review="좋은 시간을 보냈네.",
        )
        for material in MATERIALS:
            with self.subTest(material=material):
                captured = {}
                # The fake returns a data URI while recording the exact outgoing prompt.
                def fake_generate(prompt):
                    captured["prompt"] = prompt
                    return "data:image/jpeg;base64,ZmFrZQ=="

                with (
                    patch.object(theme, "analyze_diary", return_value=analysis),
                    patch.object(theme, "generate_image", side_effect=fake_generate),
                ):
                    response = theme.generate_theme_image_endpoint(
                        theme.ThemeImageRequest(
                            content="카페에서 당근 케이크를 먹었다.", material=material
                        )
                    )

                self.assertEqual(response.material, material)
                self.assertNotIn("used_keywords", response.model_dump())
                self.assertEqual(response.style_prompt, MATERIAL_PROMPTS[material])
                self.assertEqual(response.image_prompt, captured["prompt"])
                self.assertIn(analysis.image_prompt, response.image_prompt)
                self.assertIn("COMPOSITION RULES:\n" + DEFAULT_COMPOSITION, response.image_prompt)
                self.assertIn("MATERIAL STYLE:\n" + MATERIAL_PROMPTS[material], response.image_prompt)
                self.assertEqual(response.image_data_uri, "data:image/jpeg;base64,ZmFrZQ==")


class CloudflareImageApiTests(unittest.TestCase):
    def test_existing_cloudflare_image_request_shape_is_preserved(self):
        image_data = base64.b64encode(b"fake-image").decode("ascii")
        prompt = build_image_prompt("A cafe scene.", "수채화")
        captured = {}

        class FakeResponse:
            def raise_for_status(self):
                pass

            def json(self):
                return {"success": True, "result": {"image": image_data}}

        def fake_post(url, **kwargs):
            captured["url"] = url
            captured.update(kwargs)
            return FakeResponse()

        with (
            patch.dict(
                os.environ,
                {"CLOUDFLARE_ACCOUNT_ID": "test-account", "CLOUDFLARE_API_TOKEN": "test-token"},
            ),
            patch("backend.app.services.theme_image_generator.requests.post", side_effect=fake_post),
        ):
            result = generate_image(prompt)

        self.assertIn("@cf/black-forest-labs/flux-1-schnell", captured["url"])
        self.assertEqual(captured["json"], {"prompt": prompt, "steps": 4})
        self.assertEqual(captured["timeout"], 120.0)
        self.assertEqual(result, f"data:image/jpeg;base64,{image_data}")

    def test_prompt_over_limit_is_not_sent_to_cloudflare(self):
        with patch("backend.app.services.theme_image_generator.requests.post") as post:
            with self.assertRaises(ValueError):
                generate_image("x" * (MAX_IMAGE_PROMPT_LENGTH + 1))
            post.assert_not_called()


if __name__ == "__main__":
    unittest.main()
