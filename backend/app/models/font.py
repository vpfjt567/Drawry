"""fonts: independently selectable UI font options."""
from sqlalchemy import Identity, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base


class Font(Base):
    __tablename__ = "fonts"

    id: Mapped[int] = mapped_column("font_id", Integer, Identity(), primary_key=True)
    font_name: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    font_family: Mapped[str] = mapped_column(String(100), nullable=False)
