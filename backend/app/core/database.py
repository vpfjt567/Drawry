"""DB 연결. 요청마다 세션을 열고, 요청이 끝나면 닫는다."""
from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from backend.app.core.config import settings


class Base(DeclarativeBase):
    """모든 테이블 모델의 부모 클래스. Alembic이 이 메타데이터를 보고 마이그레이션을 만든다."""


# Supabase 세션 풀 한도(15개)를 다른 도구/서비스와 나눠 쓰도록 앱당 연결을 최대 2개로 제한한다.
# 초과 동시 요청은 새 연결을 더 열지 않고 최대 30초까지 기존 연결을 기다린다.
engine = (
    create_engine(
        settings.database_url,
        pool_pre_ping=True,
        pool_size=2,
        max_overflow=0,
        pool_timeout=30,
    )
    if settings.database_url
    else None
)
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
