"""DB 연결. 요청마다 세션을 열고, 요청이 끝나면 닫는다."""
from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from backend.app.core.config import settings


class Base(DeclarativeBase):
    """모든 테이블 모델의 부모 클래스. Alembic이 이 메타데이터를 보고 마이그레이션을 만든다."""


def _uses_transaction_pooler(url: str) -> bool:
    """Supabase 트랜잭션 풀러(포트 6543) 주소인지."""
    return ":6543/" in url


def _connect_args(url: str) -> dict:
    # 트랜잭션 풀러는 요청마다 다른 연결을 쓰므로, psycopg(3)이 자동으로 만드는 prepared statement를 끈다
    # (켜 두면 "prepared statement already exists" 에러). psycopg2는 원래 쓰지 않아 설정 불필요
    if _uses_transaction_pooler(url) and url.startswith("postgresql+psycopg://"):
        return {"prepare_threshold": None}
    return {}


# 연결 수(DB_POOL_SIZE, 기본 2)
# - 세션 풀러(5432): 프로젝트 전체 15개 한도를 팀원·도구가 나눠 쓰므로 앱당 2개
# - 트랜잭션 풀러(6543): 연결을 짧게 돌려 써서 10개 정도로 올려도 된다 → 동시 요청이 줄 서지 않음
# 초과 동시 요청은 새 연결을 더 열지 않고 최대 30초까지 기존 연결을 기다린다.
engine = (
    create_engine(
        settings.database_url,
        pool_pre_ping=True,
        pool_size=settings.db_pool_size,
        max_overflow=0,
        pool_timeout=30,
        connect_args=_connect_args(settings.database_url),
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
