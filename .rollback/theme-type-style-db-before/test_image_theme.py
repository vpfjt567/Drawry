"""그림 재료 프롬프트 기능의 표준 라이브러리 기반 회귀 테스트."""

import base64
import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from fastapi import HTTPException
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
from backend.app.services.storage_service import (
    StorageConfigurationError,
    StorageImageError,
    StorageUploadError,
    decode_image_data_uri,
    upload_image_data_uri,
)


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
            keywords=["카페", "당근 케이크"],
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
                    patch.object(
                        theme,
                        "validate_storage_configuration",
                    ),
                    patch.object(
                        theme,
                        "upload_image_data_uri",
                        return_value=SimpleNamespace(
                            storage_path="theme-test/2026/12/generated-image-test.jpg",
                            image_url="https://example.supabase.co/storage/v1/object/sign/private/theme-test/image.jpg?token=test",
                        ),
                    ) as upload,
                ):
                    response = theme.generate_theme_image_endpoint(
                        theme.ThemeImageRequest(
                            content="카페에서 당근 케이크를 먹었다.", material=material
                        )
                    )

                self.assertEqual(response.material, material)
                self.assertEqual(response.used_keywords, analysis.keywords)
                self.assertEqual(response.storage_path, "theme-test/2026/12/generated-image-test.jpg")
                self.assertTrue(response.image_url.startswith("https://"))
                self.assertEqual(response.style_prompt, MATERIAL_PROMPTS[material])
                self.assertEqual(response.image_prompt, captured["prompt"])
                self.assertIn(analysis.image_prompt, response.image_prompt)
                self.assertIn("COMPOSITION RULES:\n" + DEFAULT_COMPOSITION, response.image_prompt)
                self.assertIn("MATERIAL STYLE:\n" + MATERIAL_PROMPTS[material], response.image_prompt)
                upload.assert_called_once_with("data:image/jpeg;base64,ZmFrZQ==")

    def test_missing_storage_configuration_fails_before_analysis(self):
        with (
            patch.object(
                theme,
                "validate_storage_configuration",
                side_effect=StorageConfigurationError("Storage 설정 누락"),
            ),
            patch.object(theme, "analyze_diary") as analyze,
        ):
            with self.assertRaises(HTTPException) as raised:
                theme.generate_theme_image_endpoint(
                    theme.ThemeImageRequest(content="테스트", material="수채화")
                )
        self.assertEqual(raised.exception.status_code, 503)
        analyze.assert_not_called()

    def test_storage_upload_failure_returns_error_not_success(self):
        analysis = SimpleNamespace(
            image_prompt="A simple scene.",
            keywords=[],
            emotion="기쁨",
            emotion_rate=2,
            ai_summaries="요약",
            ai_review="코멘트",
        )
        with (
            patch.object(theme, "validate_storage_configuration"),
            patch.object(theme, "analyze_diary", return_value=analysis),
            patch.object(theme, "generate_image", return_value="data:image/jpeg;base64,ZmFrZQ=="),
            patch.object(theme, "upload_image_data_uri", side_effect=StorageUploadError("업로드 실패")),
        ):
            with self.assertRaises(HTTPException) as raised:
                theme.generate_theme_image_endpoint(
                    theme.ThemeImageRequest(content="테스트", material="수채화")
                )
        self.assertEqual(raised.exception.status_code, 502)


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


class SupabaseStorageTests(unittest.TestCase):
    JPEG_BYTES = b"\xff\xd8\xff\xe0" + (b"\x00" * 8) + b"\xff\xd9"
    JPEG_DATA_URI = "data:image/jpeg;base64," + base64.b64encode(JPEG_BYTES).decode("ascii")

    def test_data_uri_is_decoded_and_mime_is_checked_against_file_signature(self):
        image_bytes, mime_type, extension = decode_image_data_uri(self.JPEG_DATA_URI)
        self.assertEqual(image_bytes, self.JPEG_BYTES)
        self.assertEqual(mime_type, "image/jpeg")
        self.assertEqual(extension, ".jpg")
        with self.assertRaises(StorageImageError):
            decode_image_data_uri("data:image/png;base64," + base64.b64encode(self.JPEG_BYTES).decode("ascii"))
        with self.assertRaises(StorageImageError):
            decode_image_data_uri("data:image/jpeg;base64,not-base64!")

    def test_image_upload_and_signed_url_are_requested_with_backend_credentials(self):
        captured = []

        class FakeResponse:
            ok = True
            status_code = 200

            def json(self):
                return {"signedURL": "/object/sign/private/theme-test/image.jpg?token=short-lived"}

        def fake_post(url, **kwargs):
            captured.append((url, kwargs))
            return FakeResponse()

        with (
            patch("backend.app.services.storage_service.settings.supabase_url", "https://project.example"),
            patch("backend.app.services.storage_service.settings.supabase_service_role_key", "server-only-test-key"),
            patch("backend.app.services.storage_service.settings.supabase_storage_bucket", "private"),
            patch("backend.app.services.storage_service.requests.post", side_effect=fake_post),
        ):
            stored = upload_image_data_uri(self.JPEG_DATA_URI)

        self.assertRegex(stored.storage_path, r"^theme-test/\d{4}/\d{2}/generated-image-[0-9a-f-]+\.jpg$")
        self.assertEqual(stored.image_url, "https://project.example/storage/v1/object/sign/private/theme-test/image.jpg?token=short-lived")
        self.assertEqual(len(captured), 2)
        upload_url, upload_request = captured[0]
        self.assertIn("/storage/v1/object/private/", upload_url)
        self.assertEqual(upload_request["headers"]["Content-Type"], "image/jpeg")
        self.assertEqual(upload_request["headers"]["Authorization"], "Bearer server-only-test-key")
        self.assertEqual(upload_request["data"], self.JPEG_BYTES)
        self.assertIn("/storage/v1/object/sign/private/", captured[1][0])

    def test_upload_failure_does_not_return_a_stored_image(self):
        class FailedResponse:
            ok = False
            status_code = 403

            def json(self):
                return {"message": "permission denied"}

        with (
            patch("backend.app.services.storage_service.settings.supabase_url", "https://project.example"),
            patch("backend.app.services.storage_service.settings.supabase_service_role_key", "server-only-test-key"),
            patch("backend.app.services.storage_service.settings.supabase_storage_bucket", "private"),
            patch("backend.app.services.storage_service.requests.post", return_value=FailedResponse()),
        ):
            with self.assertRaisesRegex(StorageUploadError, "인증 또는 권한"):
                upload_image_data_uri(self.JPEG_DATA_URI)


if __name__ == "__main__":
    unittest.main()
