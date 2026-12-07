"""Cloudflare Workers AI를 이용한 테마 프롬프트 및 이미지 생성."""

import base64
import json
import os

import requests
from dotenv import load_dotenv

from backend.app.services.image_theme import ENGLISH_KEYWORDS, MAX_IMAGE_PROMPT_LENGTH

load_dotenv()

TEXT_MODEL = "@cf/meta/llama-3.2-3b-instruct"
IMAGE_MODEL = "@cf/black-forest-labs/flux-1-schnell"


class ThemeGenerationError(RuntimeError):
    """Cloudflare 테마 프롬프트 또는 이미지 생성 오류."""


def _credentials() -> tuple[str, str]:
    account_id = os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip()
    api_token = os.getenv("CLOUDFLARE_API_TOKEN", "").strip()
    if not account_id or not api_token:
        raise ThemeGenerationError("Cloudflare 설정이 없습니다. .env의 계정 ID와 API 토큰을 확인해 주세요.")
    return account_id, api_token


def _post_model(model: str, payload: dict, timeout: float) -> dict:
    account_id, api_token = _credentials()
    url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/{model}"
    try:
        response = requests.post(
            url,
            headers={"Authorization": f"Bearer {api_token}"},
            json=payload,
            timeout=timeout,
        )
        response.raise_for_status()
        result = response.json()
    except requests.Timeout as error:
        raise ThemeGenerationError("Cloudflare 요청 시간이 초과되었습니다. 잠시 후 다시 시도해 주세요.") from error
    except requests.RequestException as error:
        status = error.response.status_code if error.response is not None else None
        detail = "Cloudflare에 연결하지 못했습니다. 네트워크와 API 설정을 확인해 주세요."
        if status:
            detail = f"Cloudflare API 요청이 실패했습니다 (HTTP {status})."
        raise ThemeGenerationError(detail) from error
    except (ValueError, TypeError) as error:
        raise ThemeGenerationError("Cloudflare 응답을 JSON으로 읽지 못했습니다.") from error

    if not isinstance(result, dict) or result.get("success") is False:
        raise ThemeGenerationError("Cloudflare가 요청을 처리하지 못했습니다. 계정 권한과 모델 설정을 확인해 주세요.")
    return result


def _model_output(payload: dict):
    result = payload.get("result", {})
    raw = result.get("response") or result.get("output")
    if raw is None and result.get("choices"):
        raw = result["choices"][0].get("message", {}).get("content")
    return raw if isinstance(raw, dict) else json.loads(raw)


def generate_style_prompt(keywords: list[str]) -> dict:
    english_keywords = [ENGLISH_KEYWORDS[keyword] for keyword in keywords]
    user_prompt = (
        "Create a concise English visual-style prompt using only the selected keywords. "
        "Preserve their meanings and describe visual style only; do not invent or rewrite the scene. "
        "Return a JSON object with success (boolean), style_prompt (string), and warnings (array of strings).\n"
        f"Selected keywords: {json.dumps(english_keywords, ensure_ascii=True)}"
    )
    payload = _post_model(
        TEXT_MODEL,
        {
            "messages": [
                {"role": "system", "content": "You create concise English visual-style prompts and return JSON only."},
                {"role": "user", "content": user_prompt},
            ],
            "response_format": {"type": "json_object"},
        },
        timeout=30.0,
    )
    try:
        parsed = _model_output(payload)
    except (ValueError, KeyError, TypeError, IndexError) as error:
        raise ThemeGenerationError("Cloudflare 스타일 응답을 처리하지 못했습니다.") from error
    if (
        not isinstance(parsed, dict)
        or parsed.get("success") is not True
        or not isinstance(parsed.get("style_prompt"), str)
        or not isinstance(parsed.get("warnings", []), list)
        or not all(isinstance(item, str) for item in parsed.get("warnings", []))
    ):
        raise ThemeGenerationError("Cloudflare 스타일 응답 형식이 올바르지 않습니다.")
    return {
        "style_prompt": parsed["style_prompt"].strip(),
        "used_keywords": keywords,
        "warnings": parsed.get("warnings", []),
    }


def generate_image(prompt: str) -> str:
    if not prompt.strip():
        raise ValueError("이미지 생성 프롬프트가 비어 있습니다.")
    if len(prompt) > MAX_IMAGE_PROMPT_LENGTH:
        raise ValueError(f"이미지 프롬프트는 {MAX_IMAGE_PROMPT_LENGTH}자를 넘을 수 없습니다.")

    payload = _post_model(IMAGE_MODEL, {"prompt": prompt, "steps": 4}, timeout=120.0)
    image = payload.get("result", {}).get("image")
    if not isinstance(image, str) or not image:
        raise ThemeGenerationError("Cloudflare 이미지 응답에 그림 데이터가 없습니다.")
    try:
        base64.b64decode(image, validate=True)
    except (ValueError, TypeError) as error:
        raise ThemeGenerationError("Cloudflare 이미지 응답의 데이터 형식이 올바르지 않습니다.") from error
    return f"data:image/jpeg;base64,{image}"
