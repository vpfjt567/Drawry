"""Supabase Storage 업로드와 비공개 이미지 서명 URL 생성."""

import base64
import binascii
import re
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import PurePosixPath
from urllib.parse import quote, urljoin
from uuid import uuid4

import requests

from backend.app.core.config import settings

MAX_IMAGE_BYTES = 20 * 1024 * 1024
_DATA_URI_PATTERN = re.compile(r"^data:(image/(?:jpeg|png|webp|gif));base64$", re.IGNORECASE)
_IMAGE_SIGNATURES = (
    ("image/jpeg", ".jpg", lambda data: len(data) >= 5 and data.startswith(b"\xff\xd8\xff") and data.endswith(b"\xff\xd9")),
    ("image/png", ".png", lambda data: len(data) >= 20 and data.startswith(b"\x89PNG\r\n\x1a\n") and data.endswith(b"IEND\xaeB`\x82")),
    ("image/webp", ".webp", lambda data: len(data) >= 16 and data.startswith(b"RIFF") and data[8:12] == b"WEBP"),
    ("image/gif", ".gif", lambda data: len(data) >= 14 and data.startswith((b"GIF87a", b"GIF89a")) and data.endswith(b"\x3b")),
)


class StorageError(RuntimeError):
    """사용자에게 안전하게 전달할 수 있는 Storage 오류."""


class StorageConfigurationError(StorageError):
    """필수 Storage 설정 누락."""


class StorageImageError(StorageError):
    """잘못되었거나 지원하지 않는 이미지 데이터."""


class StorageUploadError(StorageError):
    """Storage 업로드 또는 서명 URL 발급 실패."""


@dataclass(frozen=True)
class StoredImage:
    storage_path: str
    image_url: str


def decode_image_data_uri(data_uri: str) -> tuple[bytes, str, str]:
    """data URI를 디코딩하고 MIME 선언과 파일 시그니처가 일치하는지 확인한다."""
    if not isinstance(data_uri, str) or "," not in data_uri:
        raise StorageImageError("생성 이미지 데이터 형식이 올바르지 않습니다.")

    header, encoded = data_uri.split(",", 1)
    match = _DATA_URI_PATTERN.fullmatch(header)
    if not match or not encoded:
        raise StorageImageError("지원하지 않는 이미지 형식입니다.")

    try:
        image_bytes = base64.b64decode(encoded, validate=True)
    except (binascii.Error, ValueError):
        raise StorageImageError("이미지 Base64 데이터가 손상되었습니다.") from None

    if not image_bytes or len(image_bytes) > MAX_IMAGE_BYTES:
        raise StorageImageError("이미지 데이터가 비어 있거나 허용 크기를 초과했습니다.")

    declared_mime = match.group(1).lower()
    for detected_mime, extension, signature_check in _IMAGE_SIGNATURES:
        if signature_check(image_bytes):
            if declared_mime != detected_mime:
                raise StorageImageError("이미지 형식과 MIME 타입이 일치하지 않습니다.")
            return image_bytes, detected_mime, extension

    raise StorageImageError("이미지 파일 시그니처가 올바르지 않습니다.")


def _storage_settings() -> tuple[str, str, str]:
    supabase_url = settings.supabase_url.rstrip("/")
    service_key = settings.supabase_service_role_key.strip()
    bucket = settings.supabase_storage_bucket.strip()
    if not supabase_url or not service_key or not bucket:
        raise StorageConfigurationError(
            "Storage 설정이 없습니다. 루트 .env에 SUPABASE_URL, "
            "SUPABASE_SERVICE_ROLE_KEY, SUPABASE_STORAGE_BUCKET을 설정해 주세요."
        )
    return supabase_url, service_key, bucket


def validate_storage_configuration() -> None:
    """이미지 생성을 시작하기 전에 Storage 설정 누락을 확인한다."""
    _storage_settings()


def _request_error(response: requests.Response, action: str) -> StorageUploadError:
    status = response.status_code
    if status in (401, 403):
        return StorageUploadError("Supabase Storage 인증 또는 권한이 거부되었습니다.")

    # 서버 응답 전문은 로그나 클라이언트에 노출하지 않고, 버킷 오류만 식별한다.
    try:
        payload = response.json()
    except (ValueError, requests.RequestException):
        payload = {}
    message = " ".join(
        str(payload.get(key, ""))
        for key in ("message", "error", "error_description")
        if isinstance(payload, dict)
    ).lower()
    if status == 404 or (status == 400 and "bucket" in message and "not found" in message):
        return StorageUploadError("Supabase Storage 버킷을 찾을 수 없습니다. 버킷명과 생성 여부를 확인해 주세요.")
    return StorageUploadError(f"Supabase Storage {action}에 실패했습니다 (HTTP {status}).")


def _signed_url(supabase_url: str, bucket: str, path: str, service_key: str) -> str:
    bucket_part = quote(bucket, safe="")
    path_part = quote(path, safe="/")
    endpoint = f"{supabase_url}/storage/v1/object/sign/{bucket_part}/{path_part}"
    headers = {"apikey": service_key, "Authorization": f"Bearer {service_key}"}
    try:
        response = requests.post(
            endpoint,
            headers=headers,
            json={"expiresIn": max(60, settings.supabase_signed_url_ttl_seconds)},
            timeout=20,
        )
    except requests.Timeout:
        raise StorageUploadError("이미지 접근 URL 발급 시간이 초과되었습니다.") from None
    except requests.RequestException:
        raise StorageUploadError("이미지 접근 URL을 발급하지 못했습니다.") from None

    if not response.ok:
        raise _request_error(response, "서명 URL 발급")
    try:
        payload = response.json()
    except (ValueError, requests.RequestException):
        raise StorageUploadError("Supabase Storage가 올바른 서명 URL을 반환하지 않았습니다.") from None

    signed = None
    if isinstance(payload, dict):
        signed = payload.get("signedURL") or payload.get("signedUrl")
    if not isinstance(signed, str) or not signed:
        raise StorageUploadError("Supabase Storage가 서명 URL을 반환하지 않았습니다.")
    return _absolute_signed_url(supabase_url, signed)


def _absolute_signed_url(supabase_url: str, signed: str) -> str:
    if signed.startswith(("https://", "http://")):
        return signed
    if signed.startswith("/storage/v1/"):
        return urljoin(f"{supabase_url}/", signed.lstrip("/"))
    return urljoin(f"{supabase_url}/storage/v1/", signed.lstrip("/"))


# ------------------------------------------------------------------ 서명 URL 캐시
# 서명 URL 발급은 Supabase(싱가포르)까지 왕복이 필요해 화면마다 0.5~1초가 걸린다.
# 같은 그림은 만료 10분 전까지 발급해 둔 URL을 다시 쓴다 → 응답이 빨라지고, 주소가 같아서 브라우저가 그림도 캐시해서 다시 받지 않는다.
# 서버 메모리에만 두며(재시작하면 비워짐), 그림을 지우면 그 경로를 캐시에서도 뺀다.
_SIGNED_URL_CACHE: dict[str, tuple[str, float]] = {}  # 경로 → (서명 URL, 만료 시각 epoch초)
_SIGNED_URL_CACHE_LOCK = threading.Lock()
_SIGNED_URL_REUSE_MARGIN_SECONDS = 600


def _signed_url_ttl() -> int:
    return max(60, settings.supabase_signed_url_ttl_seconds)


def _cached_signed_url(path: str) -> str | None:
    with _SIGNED_URL_CACHE_LOCK:
        cached = _SIGNED_URL_CACHE.get(path)
    if cached and time.time() < cached[1] - min(_SIGNED_URL_REUSE_MARGIN_SECONDS, _signed_url_ttl() // 2):
        return cached[0]
    return None


def _remember_signed_url(path: str, url: str, issued_at: float) -> None:
    with _SIGNED_URL_CACHE_LOCK:
        _SIGNED_URL_CACHE[path] = (url, issued_at + _signed_url_ttl())


def forget_signed_url(path: str) -> None:
    with _SIGNED_URL_CACHE_LOCK:
        _SIGNED_URL_CACHE.pop(path, None)


def create_signed_image_urls(storage_paths: list[str | None]) -> dict[str, str | None]:
    """여러 비공개 이미지 경로의 URL을 Storage 일괄 API로 한 번에 발급한다 (캐시에 있으면 재사용)."""
    result: dict[str, str | None] = {}
    paths_to_sign: list[str] = []
    for path in storage_paths:
        if not path:
            continue
        if path.startswith(("https://", "http://")):
            result[path] = path
        elif path not in result:
            cached = _cached_signed_url(path)
            result[path] = cached
            if cached is None:
                paths_to_sign.append(path)

    if not paths_to_sign:
        return result

    supabase_url, service_key, bucket = _storage_settings()
    endpoint = f"{supabase_url}/storage/v1/object/sign/{quote(bucket, safe='')}"
    headers = {"apikey": service_key, "Authorization": f"Bearer {service_key}"}
    issued_at = time.time()
    try:
        response = requests.post(
            endpoint,
            headers=headers,
            json={
                "expiresIn": _signed_url_ttl(),
                "paths": paths_to_sign,
            },
            timeout=20,
        )
    except requests.Timeout:
        raise StorageUploadError("이미지 접근 URL 발급 시간이 초과되었습니다.") from None
    except requests.RequestException:
        raise StorageUploadError("이미지 접근 URL을 발급하지 못했습니다.") from None

    if not response.ok:
        raise _request_error(response, "서명 URL 일괄 발급")
    try:
        payload = response.json()
    except (ValueError, requests.RequestException):
        raise StorageUploadError("Supabase Storage가 올바른 서명 URL을 반환하지 않았습니다.") from None
    if not isinstance(payload, list):
        raise StorageUploadError("Supabase Storage가 올바른 서명 URL 목록을 반환하지 않았습니다.")

    for index, item in enumerate(payload):
        if not isinstance(item, dict):
            continue
        path = item.get("path")
        if path not in result and index < len(paths_to_sign):
            path = paths_to_sign[index]
        signed = item.get("signedURL") or item.get("signedUrl")
        if path in result and isinstance(signed, str) and signed:
            result[path] = _absolute_signed_url(supabase_url, signed)
            _remember_signed_url(path, result[path], issued_at)
    return result


def create_signed_image_url(storage_path: str) -> str:
    """Storage 객체 경로는 서명 URL로 바꾸고, 개발용 mock URL은 그대로 반환한다."""
    if storage_path.startswith(("https://", "http://")):
        return storage_path
    cached = _cached_signed_url(storage_path)
    if cached:
        return cached
    supabase_url, service_key, bucket = _storage_settings()
    issued_at = time.time()
    url = _signed_url(supabase_url, bucket, storage_path, service_key)
    _remember_signed_url(storage_path, url, issued_at)
    return url


def upload_image_data_uri(data_uri: str, object_path_prefix: str | None = None) -> StoredImage:
    """검증한 data URI를 UUID 경로로 Storage에 저장하고 만료 URL을 반환한다."""
    image_bytes, mime_type, extension = decode_image_data_uri(data_uri)
    supabase_url, service_key, bucket = _storage_settings()

    now = datetime.now(timezone.utc)
    filename = f"generated-image-{uuid4()}{extension}"
    if object_path_prefix is None:
        object_path_prefix = str(PurePosixPath("theme-test", now.strftime("%Y"), now.strftime("%m")))
    prefix_path = PurePosixPath(object_path_prefix)
    if prefix_path.is_absolute() or ".." in prefix_path.parts:
        raise StorageImageError("이미지 저장 경로가 올바르지 않습니다.")
    storage_path = str(prefix_path / filename)
    endpoint = (
        f"{supabase_url}/storage/v1/object/{quote(bucket, safe='')}/"
        f"{quote(storage_path, safe='/')}"
    )
    headers = {
        "apikey": service_key,
        "Authorization": f"Bearer {service_key}",
        "Content-Type": mime_type,
        "x-upsert": "false",
    }
    try:
        response = requests.post(endpoint, headers=headers, data=image_bytes, timeout=30)
    except requests.Timeout:
        raise StorageUploadError("이미지 Storage 업로드 시간이 초과되었습니다.") from None
    except requests.RequestException:
        raise StorageUploadError("이미지를 Supabase Storage에 업로드하지 못했습니다.") from None

    if not response.ok:
        raise _request_error(response, "업로드")

    try:
        image_url = _signed_url(supabase_url, bucket, storage_path, service_key)
    except StorageError:
        try:
            delete_storage_object(storage_path)
        except StorageError:
            pass
        raise
    return StoredImage(storage_path=storage_path, image_url=image_url)


def delete_storage_object(storage_path: str) -> None:
    """Storage 객체 하나를 지운다 (DB 저장 실패 정리, 일기 삭제, 그림 교체 등)."""
    forget_signed_url(storage_path)
    supabase_url, service_key, bucket = _storage_settings()
    endpoint = (
        f"{supabase_url}/storage/v1/object/{quote(bucket, safe='')}/"
        f"{quote(storage_path, safe='/')}"
    )
    headers = {"apikey": service_key, "Authorization": f"Bearer {service_key}"}
    try:
        response = requests.delete(endpoint, headers=headers, timeout=20)
    except requests.RequestException:
        raise StorageUploadError("저장에 실패한 이미지 임시 파일을 정리하지 못했습니다.") from None
    if not response.ok:
        raise _request_error(response, "임시 이미지 정리")


def list_storage_files(prefix: str, *, max_depth: int = 4) -> list[str]:
    """prefix(예: 'diaries/<user_id>') 아래의 모든 파일 경로. 하위 폴더도 max_depth 단계까지 찾는다.
    Supabase Storage 목록 API는 한 단계씩만 보여 주므로(폴더는 id가 없음) 폴더마다 다시 조회한다.
    """
    supabase_url, service_key, bucket = _storage_settings()
    endpoint = f"{supabase_url}/storage/v1/object/list/{quote(bucket, safe='')}"
    headers = {"apikey": service_key, "Authorization": f"Bearer {service_key}"}
    files: list[str] = []

    def walk(folder: str, depth: int) -> None:
        offset = 0
        while True:
            try:
                response = requests.post(
                    endpoint,
                    headers=headers,
                    json={"prefix": folder, "limit": 1000, "offset": offset},
                    timeout=20,
                )
            except requests.RequestException:
                raise StorageUploadError("이미지 목록을 불러오지 못했습니다.") from None
            if not response.ok:
                raise _request_error(response, "이미지 목록 조회")
            items = response.json()
            for item in items:
                path = f"{folder}/{item['name']}"
                if item.get("id"):  # 파일
                    files.append(path)
                elif depth < max_depth:  # 폴더
                    walk(path, depth + 1)
            if len(items) < 1000:
                return
            offset += 1000

    walk(prefix.strip("/"), 1)
    return files


def delete_storage_objects(storage_paths: list[str]) -> None:
    """여러 파일을 한 번에 지운다 (Supabase Storage 일괄 삭제, 100개씩)."""
    if not storage_paths:
        return
    for path in storage_paths:
        forget_signed_url(path)
    supabase_url, service_key, bucket = _storage_settings()
    endpoint = f"{supabase_url}/storage/v1/object/{quote(bucket, safe='')}"
    headers = {"apikey": service_key, "Authorization": f"Bearer {service_key}"}
    for start in range(0, len(storage_paths), 100):
        try:
            response = requests.delete(
                endpoint, headers=headers, json={"prefixes": storage_paths[start:start + 100]}, timeout=30
            )
        except requests.RequestException:
            raise StorageUploadError("이미지를 삭제하지 못했습니다.") from None
        if not response.ok:
            raise _request_error(response, "이미지 일괄 삭제")
