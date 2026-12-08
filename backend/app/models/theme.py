"""themes: 그림 테마 목록 (크레파스, 수채화, 웹툰, 색연필 ...). 고정 목록이라 숫자 ID를 쓴다."""
from sqlalchemy import Identity, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base


class Theme(Base):
    __tablename__ = "themes"

    # DB 컬럼 이름은 theme_id (최병일 2026-12-08 변경). 코드에서는 계속 theme.id 로 쓴다
    id: Mapped[int] = mapped_column("theme_id", Integer, Identity(), primary_key=True)
    img_type: Mapped[str] = mapped_column(String(20), nullable=False, unique=True)  # 크레파스, 수채화 ...
    type_style: Mapped[str] = mapped_column(Text, nullable=False)  # 이미지 프롬프트에 붙일 그림 특징 (영어)
    font: Mapped[str | None] = mapped_column(String(50), nullable=True)  # 화면 폰트 (회의 후 결정)
