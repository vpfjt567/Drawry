"""DB 연결. 요청마다 세션을 열고, 요청이 끝나면 닫는다."""
from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from backend.app.core.config import settings


class Base(DeclarativeBase):
    """모든 테이블 모델의 부모 클래스. Alembic이 이 메타데이터를 보고 마이그레이션을 만든다."""


# pool_pre_ping: 오래 놀던 연결이 끊겼으면 자동으로 다시 연결
engine = create_engine(settings.database_url, pool_pre_ping=True) if settings.database_url else None
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    """FastAPI 의존성: 라우터에서 db: Session = Depends(get_db) 로 사용."""
    if engine is None:
        raise RuntimeError("DATABASE_URL이 설정되지 않았습니다. 루트 .env를 확인하세요.")
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
