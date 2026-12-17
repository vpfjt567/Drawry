"""DB 테마 프롬프트, Cloudflare 요청 및 Supabase Storage 회귀 테스트."""

import base64
import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from fastapi import HTTPException
from pydantic import ValidationError

from backend.app.api import diary, theme
from backend.app.schemas.diary import DiaryAnalysis
from backend.app.services.image_theme import (
    DEFAULT_COMPOSITION,
    MAX_IMAGE_PROMPT_LENGTH,
    build_diary_image_prompt,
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


class DatabaseThemePromptTests(unittest.TestCase):
    def test_prompt_uses_supplied_database_style_without_local_fallback(self):
        db_style = "TEST DB STYLE: fine blue ink lines and hand-painted gold light."
        prompt = build_diary_image_prompt(
            "A person walks beside a river at sunset.",
            "DB 테마",
            db_style,
        )
        self.assertIn("VISUAL SCENE:\nA person walks beside a river at sunset.", prompt)
        self.assertNotIn("DIARY SUMMARY:", prompt)
        self.assertIn("THEME STYLE (rendering only):\n" + db_style, prompt)
        self.assertIn("Do not show crayons, colored pencils, brushes, paint, or other art tools/materials as props", prompt)
        self.assertIn("COMPOSITION RULES:\n" + DEFAULT_COMPOSITION, prompt)
        self.assertNotIn("Authentic children's wax crayon", prompt)
        self.assertNotIn("watercolor and opaque gouache", prompt)

    def test_prompt_requires_theme_name_and_style_together(self):
        with self.assertRaises(ValueError):
            build_image_prompt("A river scene.", "수채화", None)
        with self.assertRaises(ValueError):
            build_image_prompt("A river scene.", "수채화", " ")

    def test_oversized_db_style_is_shortened_to_limit(self):
        # 2026-12 변경: 테마 설명이 너무 길면 거절하지 않고 테마 설명을 줄여서 장면은 지킨다
        prompt = build_diary_image_prompt("A scene.", "DB 테마", "x" * MAX_IMAGE_PROMPT_LENGTH)
        self.assertLessEqual(len(prompt), MAX_IMAGE_PROMPT_LENGTH)
        self.assertIn("VISUAL SCENE:\nA scene.", prompt)
        self.assertIn("…", prompt)

    def test_theme_options_are_loaded_from_database(self):
        themes = [
            SimpleNamespace(id=1, img_type="DB 크레파스", type_style="DB crayon style"),
            SimpleNamespace(id=2, img_type="DB 웹툰", type_style="DB webtoon style"),
        ]
        db = SimpleNamespace(scalars=lambda _query: SimpleNamespace(all=lambda: themes))
        self.assertEqual(theme.get_theme_options(db), {"materials": ["DB 크레파스", "DB 웹툰"]})

    def test_theme_test_generation_uses_database_type_style(self):
        selected_theme = SimpleNamespace(
            id=7,
            img_type="DB 전용 테마",
            type_style="A unique database-only visual style.",
        )
        db = SimpleNamespace(scalar=lambda _query: selected_theme)
        analysis = DiaryAnalysis(
            emotion="기쁨",
            emotion_rate=3,
            keywords=["산책"],
            image_prompt="A person walks beside a river.",
            ai_summaries="강가를 산책하며 기분이 좋아졌다.",
            ai_review="좋은 산책이었겠다.",
        )
        captured = {}

        def fake_generate(prompt):
            captured["prompt"] = prompt
            return "data:image/jpeg;base64,ZmFrZQ=="

        with (
            patch.object(theme, "validate_storage_configuration"),
            patch.object(theme, "analyze_diary", return_value=analysis),
            patch.object(theme, "generate_image", side_effect=fake_generate),
            patch.object(
                theme,
                "upload_image_data_uri",
                return_value=SimpleNamespace(storage_path="diary/test.jpg", image_url="https://example.test/signed"),
            ) as upload,
        ):
            response = theme.generate_theme_image_endpoint(
                theme.ThemeImageRequest(content="강가를 산책했다.", material="DB 전용 테마"), db
            )

        self.assertEqual(response.material, "DB 전용 테마")
        self.assertEqual(response.style_prompt, selected_theme.type_style)
        self.assertNotIn(analysis.ai_summaries, captured["prompt"])
        self.assertIn(analysis.image_prompt, captured["prompt"])
        self.assertIn(selected_theme.type_style, captured["prompt"])
        self.assertEqual(response.image_prompt, captured["prompt"])
        upload.assert_called_once_with("data:image/jpeg;base64,ZmFrZQ==")

    def test_unknown_theme_is_rejected(self):
        db = SimpleNamespace(scalar=lambda _query: None)
        with self.assertRaises(HTTPException) as raised:
            theme.generate_theme_image_endpoint(
                theme.ThemeImageRequest(content="일기", material="없는 테마"), db
            )
        self.assertEqual(raised.exception.status_code, 422)

    def test_diary_analyze_uses_database_style(self):
        selected_theme = SimpleNamespace(img_type="DB 수채화", type_style="DB watercolor style")
        db = SimpleNamespace(scalar=lambda _query: selected_theme)
        analysis = DiaryAnalysis(
            emotion="평온",
            emotion_rate=2,
            keywords=["강가"],
            image_prompt="A person rests beside a river.",
            ai_summaries="강가에서 잠시 쉬었다.",
            ai_review="잠깐의 휴식도 좋지.",
        )
        with patch.object(diary, "analyze_diary", return_value=analysis):
            response = diary.analyze_diary_endpoint(
                diary.DiaryRequest(content="강가에서 쉬었다.", theme="DB 수채화"), db
            )
        self.assertIn("DB watercolor style", response.image_prompt)
        # 2026-12 변경: 일기 요약(ai_summaries)은 이미지 프롬프트에 넣지 않고 대표 장면(image_prompt)만 쓴다
        self.assertIn("A person rests beside a river.", response.image_prompt)
        self.assertNotIn("강가에서 잠시 쉬었다.", response.image_prompt)


class ThemeApiErrorTests(unittest.TestCase):
    def test_invalid_theme_request_shape_is_rejected(self):
        with self.assertRaises(ValidationError):
            theme.ThemeImageRequest.model_validate({"content": "일기"})
        with self.assertRaises(ValidationError):
            theme.ThemeImageRequest.model_validate({"content": "일기", "material": ""})

    def test_missing_storage_configuration_fails_before_analysis(self):
        db = SimpleNamespace(scalar=lambda _query: SimpleNamespace(img_type="테마", type_style="DB style"))
        with (
            patch.object(theme, "validate_storage_configuration", side_effect=StorageConfigurationError("누락")),
            patch.object(theme, "analyze_diary") as analyze,
        ):
            with self.assertRaises(HTTPException) as raised:
                theme.generate_theme_image_endpoint(
                    theme.ThemeImageRequest(content="테스트", material="테마"), db
                )
        self.assertEqual(raised.exception.status_code, 503)
        analyze.assert_not_called()

    def test_storage_upload_failure_returns_error_not_success(self):
        selected_theme = SimpleNamespace(img_type="테마", type_style="DB style")
        db = SimpleNamespace(scalar=lambda _query: selected_theme)
        analysis = DiaryAnalysis(
            emotion="기쁨",
            emotion_rate=2,
            keywords=[],
            image_prompt="A simple scene.",
            ai_summaries="짧은 요약",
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
                    theme.ThemeImageRequest(content="테스트", material="테마"), db
                )
        self.assertEqual(raised.exception.status_code, 502)


class CloudflareImageApiTests(unittest.TestCase):
    def test_existing_cloudflare_image_request_shape_is_preserved(self):
        # 생성기가 이미지 형식(JPEG 시작·끝 표시)을 검사하므로 진짜 JPEG 모양의 바이트를 쓴다
        image_data = base64.b64encode(b"\xff\xd8\xff\xe0" + (b"\x00" * 8) + b"\xff\xd9").decode("ascii")
        prompt = build_image_prompt("A cafe scene.", "수채화", "Database watercolor style.")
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
