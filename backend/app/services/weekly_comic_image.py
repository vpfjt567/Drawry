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


def square_panel_bytes(data_uri: str) -> bytes:
    """Contain a generated image on a square canvas without cropping or distortion."""
    try:
        image_bytes, _, _ = decode_image_data_uri(data_uri)
        from PIL import Image
        with Image.open(BytesIO(image_bytes)) as source:
            source.load()
            image = source.convert("RGB")
            image.thumbnail((768, 768), Image.Resampling.LANCZOS)
            canvas = Image.new("RGB", (768, 768), "white")
            canvas.paste(image, ((768 - image.width) // 2, (768 - image.height) // 2))
            output = BytesIO()
            canvas.save(output, format="PNG", optimize=True)
            return output.getvalue()
    except Exception as error:
        raise WeeklyComicImageError("생성된 패널 이미지를 정사각형으로 변환하지 못했습니다.") from error


def compose_square_comic(panel_data: list[bytes]) -> str:
    """Compose four equal square panels into a square 2x2 PNG data URI."""
    if len(panel_data) != 4:
        raise WeeklyComicImageError("한주만화 합성에는 패널 이미지 네 장이 필요합니다.")
    try:
        from PIL import Image
        canvas = Image.new("RGB", (1536, 1536), "#ded8d0")
        for index, payload in enumerate(panel_data):
            with Image.open(BytesIO(payload)) as panel:
                panel = panel.convert("RGB").resize((752, 752), Image.Resampling.LANCZOS)
                x = (index % 2) * 768
                y = (index // 2) * 768
                canvas.paste(panel, (x + 8, y + 8))
        output = BytesIO()
        canvas.save(output, format="PNG", optimize=True)
        import base64
        return "data:image/png;base64," + base64.b64encode(output.getvalue()).decode("ascii")
    except Exception as error:
        raise WeeklyComicImageError("네 장의 패널을 한 장의 이미지로 합성하지 못했습니다.") from error
