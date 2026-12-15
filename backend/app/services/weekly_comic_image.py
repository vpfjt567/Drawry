"""Validate generated weekly-comic images without cropping or changing their format."""

from io import BytesIO

from backend.app.services.storage_service import StorageImageError, decode_image_data_uri


class WeeklyComicImageError(ValueError):
    """The generated weekly-comic image is not readable."""


def normalize_weekly_comic_image(data_uri: str) -> str:
    """Keep original bytes, format, and aspect ratio after checking that the image decodes."""
    try:
        image_bytes, _, _ = decode_image_data_uri(data_uri)
        from PIL import Image, UnidentifiedImageError

        with Image.open(BytesIO(image_bytes)) as source:
            source.verify()
        with Image.open(BytesIO(image_bytes)) as source:
            source.load()
    except ImportError as error:
        raise WeeklyComicImageError("Pillow가 설치되지 않았습니다. requirements.txt를 설치해 주세요.") from error
    except (StorageImageError, UnidentifiedImageError, OSError, ValueError) as error:
        raise WeeklyComicImageError("생성된 이미지 파일을 읽을 수 없습니다.") from error
    return data_uri
