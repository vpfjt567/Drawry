"""Cloudflare Workers AI를 이용한 테마 프롬프트 및 이미지 생성."""

import base64
import logging
import os
import time
from dataclasses import dataclass

import requests
from dotenv import load_dotenv

from backend.app.services.image_theme import MAX_IMAGE_PROMPT_LENGTH

load_dotenv()


IMAGE_MODEL = "@cf/black-forest-labs/flux-2-klein-9b"
logger = logging.getLogger(__name__)

IMAGE_FAILURE_MESSAGES = {
    "quota": "무료 그리기를 다 사용했어요! 사용량이 초기화되는 최대 24시간 뒤에 다시 시도해 주세요.",
    "not_connected": "그림을 그리려면 Cloudflare 계정을 연결해 주세요! 계정 설정에서 연결할 수 있어요.",
    "credits": "연결된 Cloudflare 계정의 그림 생성 사용량이 부족해요. 계정 사용량을 확인해 주세요.",
    "rate_limit": "지금 그림 요청이 몰리고 있어요. 잠깐 쉬었다가 다시 그려 주세요!",
    "service": "Cloudflare 연결을 확인하지 못했어요. 계정 연결 상태를 확인해 주세요.",
    "safety": "이 장면은 그림 서비스의 안전 기준에 걸렸어요. 표현을 확인한 뒤 다시 시도해 주세요.",
    "request": "그림 요청을 처리하지 못했어요. 일기 내용이나 그림체를 확인하고 다시 그려 주세요.",
    "server": "그림을 그려 주는 서비스가 잠시 쉬고 있어요. 조금 뒤에 다시 시도해 주세요!",
    "timeout": "그림을 그리는 데 시간이 너무 오래 걸렸어요. 다시 한번 시도해 주세요!",
    "network": "그림 서비스에 연결하지 못했어요. 인터넷 연결을 확인하고 다시 시도해 주세요.",
    "image": "그림 파일을 제대로 받지 못했어요. 한 번 더 그려 주세요!",
    "unknown": "그림을 만들지 못했어요. 잠시 후 다시 시도해 주세요.",
}

IMAGE_FAILURE_CODES = {kind: f"IMAGE_{kind.upper()}" for kind in IMAGE_FAILURE_MESSAGES}
IMAGE_FAILURE_CODES.update(image="IMAGE_INVALID_FILE", unknown="IMAGE_GENERATION_FAILED")


class ThemeGenerationError(RuntimeError):
    """Cloudflare 이미지 생성 오류."""

    def __init__(
        self,
        message: str,
        *,
        retryable: bool = False,
        retry_after: float | None = None,
        api_retries: int = 0,
        user_message: str | None = None,
    ):
        super().__init__(message)
        self.retryable = retryable
        self.retry_after = retry_after
        self.api_retries = api_retries
        self.user_message = user_message


def image_failure_message(error: Exception) -> str:
    if isinstance(error, ThemeGenerationError) and error.user_message:
        return error.user_message
    return IMAGE_FAILURE_MESSAGES["unknown"]


def image_failure_code(error: Exception) -> str:
    message = image_failure_message(error)
    return next((IMAGE_FAILURE_CODES[kind] for kind, value in IMAGE_FAILURE_MESSAGES.items()
                 if value == message), IMAGE_FAILURE_CODES["unknown"])


def _failure_kind(status: int | None, body: object) -> str:
    errors = body.get("errors", []) if isinstance(body, dict) else []
    if not isinstance(errors, list):
        errors = []
    messages = " ".join(str(item.get("message", "")) for item in errors if isinstance(item, dict)).lower()
    if "used up your daily free allocation" in messages:
        return "quota"
    if any(text in messages for text in ("insufficient credits", "credits exhausted", "credit balance is too low")):
        return "credits"
    if "8007" in {str(item.get("code")) for item in errors if isinstance(item, dict)}:
        return "safety"
    if status == 429:
        return "rate_limit"
    if status == 402:
        return "credits"
    if status in (401, 403):
        return "service"
    if status in (408, 504):
        return "timeout"
    if status in (500, 502, 503):
        return "server"
    if status in (413, 422) or (status == 400 and "invalid prompt" in messages):
        return "request"
    return "network" if status is None else "unknown"


@dataclass(frozen=True)
class GeneratedImage:
    image_data_uri: str
    api_retries: int


def _credentials() -> tuple[str, str]:
    account_id = os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip()
    api_token = os.getenv("CLOUDFLARE_API_TOKEN", "").strip()
    if not account_id or not api_token:
        raise ThemeGenerationError("Cloudflare 설정이 없습니다.", user_message=IMAGE_FAILURE_MESSAGES["not_connected"])
    return account_id, api_token


def _image_data_uri(encoded: str) -> str:
    """Label Cloudflare's original image bytes with their detected supported format."""
    try:
        image = base64.b64decode(encoded, validate=True)
    except (ValueError, TypeError) as error:
        raise ThemeGenerationError("Cloudflare 이미지 응답의 데이터 형식이 올바르지 않습니다.", retryable=True,
                                   user_message=IMAGE_FAILURE_MESSAGES["image"]) from error
    if image.startswith(b"\xff\xd8\xff") and image.endswith(b"\xff\xd9"):
        mime = "image/jpeg"
    elif image.startswith(b"\x89PNG\r\n\x1a\n") and image.endswith(b"IEND\xaeB`\x82"):
        mime = "image/png"
    elif image.startswith(b"RIFF") and image[8:12] == b"WEBP":
        mime = "image/webp"
    elif image.startswith((b"GIF87a", b"GIF89a")) and image.endswith(b"\x3b"):
        mime = "image/gif"
    else:
        raise ThemeGenerationError("Cloudflare가 지원하지 않거나 손상된 이미지 형식을 반환했습니다.", retryable=True,
                                   user_message=IMAGE_FAILURE_MESSAGES["image"])
    return f"data:{mime};base64,{encoded}"


def _post_model(
    model: str,
    payload: dict,
    timeout: float,
    credentials: tuple[str, str] | None = None,
) -> dict:
    account_id, api_token = credentials or _credentials()
    url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/{model}"
    try:
        if model.startswith("@cf/black-forest-labs/flux-2-"):
            # FLUX.2 Workers AI endpoints require multipart/form-data, including
            # text-only generation. Passing each value through `files` makes
            # requests set the multipart boundary in Content-Type automatically.
            response = requests.post(
                url,
                headers={"Authorization": f"Bearer {api_token}"},
                files=[(key, (None, str(value))) for key, value in payload.items()],
                timeout=timeout,
            )
        else:
            response = requests.post(
                url,
                headers={"Authorization": f"Bearer {api_token}"},
                json=payload,
                timeout=timeout,
            )
        response.raise_for_status()
        result = response.json()
    except requests.Timeout as error:
        raise ThemeGenerationError(
            "Cloudflare 요청 시간이 초과되었습니다. 잠시 후 다시 시도해 주세요.",
            retryable=True,
            user_message=IMAGE_FAILURE_MESSAGES["timeout"],
        ) from error
    except requests.RequestException as error:
        status = error.response.status_code if error.response is not None else None
        detail = "Cloudflare에 연결하지 못했습니다. 네트워크와 API 설정을 확인해 주세요."
        error_body = {}
        if status:
            detail = f"Cloudflare API 요청이 실패했습니다 (HTTP {status})."
            try:
                error_body = error.response.json() if error.response is not None else {}
            except (ValueError, TypeError):
                error_body = {}
            if isinstance(error_body, dict):
                cloudflare_errors = error_body.get("errors")
                if isinstance(cloudflare_errors, list):
                    codes = [
                        str(item["code"])
                        for item in cloudflare_errors
                        if isinstance(item, dict) and item.get("code") is not None
                    ]
                    messages = [
                        str(item["message"]).strip()
                        for item in cloudflare_errors
                        if isinstance(item, dict) and item.get("message")
                    ]
                    if codes:
                        detail += f" (Cloudflare code(s): {', '.join(codes[:5])})"
                    if messages:
                        detail += f" {' | '.join(messages)[:500]}"
        kind = _failure_kind(status, error_body)
        logger.warning("image_generation_request_failed status=%s kind=%s error_type=%s codes=%s",
                       status, kind, type(error).__name__,
                       [item.get("code") for item in error_body.get("errors", []) if isinstance(item, dict)]
                       if isinstance(error_body, dict) and isinstance(error_body.get("errors"), list) else [])
        retryable = status is None or status in (408, 425) or status >= 500
        if status == 429:
            # Rate limit은 재시도할 수 있지만 계정 크레딧/사용량 소진은 반복하지 않는다.
            error_text = str(error_body).lower()
            quota_markers = ("quota", "usage exceeded", "credit", "billing", "payment required")
            retryable = kind != "quota" and not any(marker in error_text for marker in quota_markers)
        retry_after = None
        if error.response is not None:
            try:
                retry_after = float(error.response.headers.get("Retry-After", "")) or None
            except (TypeError, ValueError):
                retry_after = None
        raise ThemeGenerationError(detail, retryable=retryable, retry_after=retry_after,
                                   user_message=IMAGE_FAILURE_MESSAGES[kind]) from error
    except (ValueError, TypeError) as error:
        raise ThemeGenerationError("Cloudflare 응답을 JSON으로 읽지 못했습니다.", retryable=True,
                                   user_message=IMAGE_FAILURE_MESSAGES["image"]) from error

    if not isinstance(result, dict) or result.get("success") is False:
        kind = _failure_kind(400, result) if isinstance(result, dict) else "image"
        raise ThemeGenerationError("Cloudflare가 요청을 처리하지 못했습니다.",
                                   user_message=IMAGE_FAILURE_MESSAGES[kind])
    return result


def generate_image_with_retries(
    prompt: str,
    max_retries: int = 2,
    credentials: tuple[str, str] | None = None,
) -> GeneratedImage:
    if not prompt.strip():
        raise ValueError("이미지 생성 프롬프트가 비어 있습니다.")
    if len(prompt) > MAX_IMAGE_PROMPT_LENGTH:
        raise ValueError(f"이미지 프롬프트는 {MAX_IMAGE_PROMPT_LENGTH}자를 넘을 수 없습니다.")

    api_retries = 0
    for attempt in range(max_retries + 1):
        try:
            payload = _post_model(
                IMAGE_MODEL,
                {"prompt": prompt, "width": 1024, "height": 1024},
                timeout=120.0,
                credentials=credentials,
            )
            result = payload.get("result")
            image = result.get("image") if isinstance(result, dict) else None
            if not isinstance(image, str) or not image:
                raise ThemeGenerationError("Cloudflare 이미지 응답에 그림 데이터가 없습니다.", retryable=True,
                                           user_message=IMAGE_FAILURE_MESSAGES["image"])
            return GeneratedImage(_image_data_uri(image), api_retries)
        except ThemeGenerationError as error:
            if not error.retryable or attempt >= max_retries:
                raise ThemeGenerationError(
                    str(error),
                    retryable=error.retryable,
                    retry_after=error.retry_after,
                    api_retries=api_retries,
                    user_message=error.user_message,
                ) from error
            delay = error.retry_after if error.retry_after is not None else min(2 ** attempt, 8)
            time.sleep(max(0.0, min(delay, 20.0)))
            api_retries += 1
    raise ThemeGenerationError("Cloudflare 이미지 생성 재시도를 완료하지 못했습니다.")


def generate_image(prompt: str, credentials: tuple[str, str] | None = None) -> str:
    """기존 이미지 생성 호출부는 이전과 같이 단일 요청을 사용한다."""
    if not prompt.strip():
        raise ValueError("이미지 생성 프롬프트가 비어 있습니다.")
    if len(prompt) > MAX_IMAGE_PROMPT_LENGTH:
        raise ValueError(f"이미지 프롬프트는 {MAX_IMAGE_PROMPT_LENGTH}자를 넘을 수 없습니다.")
    payload = _post_model(
        IMAGE_MODEL,
        {"prompt": prompt, "width": 1024, "height": 1024},
        timeout=120.0,
        credentials=credentials,
    )
    result = payload.get("result")
    image = result.get("image") if isinstance(result, dict) else None
    if not isinstance(image, str) or not image:
        raise ThemeGenerationError("Cloudflare 이미지 응답에 그림 데이터가 없습니다.",
                                   user_message=IMAGE_FAILURE_MESSAGES["image"])
    return _image_data_uri(image)
