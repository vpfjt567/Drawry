"""주간만화 생성 이미지에서 안전한 중앙 영역을 잘라 정확한 10:7 JPEG로 만든다."""

import base64
from io import BytesIO

from backend.app.services.storage_service import decode_image_data_uri

WEEKLY_COMIC_SIZE = (1000, 700)


class WeeklyComicImageError(ValueError):
    """주간만화 이미지를 정해진 가로세로 비율로 만들지 못했다."""


def normalize_weekly_comic_image(data_uri: str) -> str:
    image_bytes, _, _ = decode_image_data_uri(data_uri)
    try:
        from PIL import Image, ImageDraw, ImageOps, UnidentifiedImageError

        with Image.open(BytesIO(image_bytes)) as source:
            source.load()
            landscape = ImageOps.fit(
                source.convert("RGB"),
                WEEKLY_COMIC_SIZE,
                method=Image.Resampling.LANCZOS,
                centering=(0.5, 0.5),
            )
        ImageDraw.Draw(landscape).rectangle(
            (0, 0, WEEKLY_COMIC_SIZE[0] - 1, WEEKLY_COMIC_SIZE[1] - 1),
            outline="#40342D",
            width=4,
        )
    except ImportError as error:
        raise WeeklyComicImageError("Pillow가 설치되지 않았습니다. requirements.txt를 설치해 주세요.") from error
    except (UnidentifiedImageError, OSError, ValueError) as error:
        raise WeeklyComicImageError("생성된 만화 이미지를 10:7 비율로 변환하지 못했습니다.") from error

    output = BytesIO()
    landscape.save(output, format="JPEG", quality=92, optimize=True)
    encoded = base64.b64encode(output.getvalue()).decode("ascii")
    return f"data:image/jpeg;base64,{encoded}"
