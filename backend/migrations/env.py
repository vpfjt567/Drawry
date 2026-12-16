"""Alembic 실행 환경. .env의 DATABASE_URL로 접속하고, 모델 메타데이터를 기준으로 비교한다."""
from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, pool

from backend.app.core.config import settings
from backend.app.core.database import Base
import backend.app.models  # noqa: F401  (모든 모델을 등록해야 autogenerate가 테이블을 인식한다)

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def include_object(obj, name, type_, reflected, compare_to):
    # Supabase가 관리하는 다른 스키마(auth, storage 등)는 건드리지 않는다
    if type_ == "table" and obj.schema not in (None, "public"):
        return False
    # users.id -> auth.users.id 외래키는 모델에 없으므로, autogenerate가 지우려 하지 않게 제외한다
    if type_ == "foreign_key_constraint" and getattr(obj, "referred_table", None) is not None:
        if obj.referred_table.schema == "auth":
            return False
    if type_ == "foreign_key_constraint" and name == "fk_users_auth_users":
        return False
    # 마이그레이션에서만 만드는 특수 인덱스 (모델로 표현하기 어려움)
    if type_ == "index" and name in ("uq_friendships_pair", "ix_diary_analyses_keywords"):
        return False
    # diary_embedding(pgvector)은 아직 모델이 없다 (pgvector 패키지 필요). 모델이 생기기 전까지 비교에서 제외
    if type_ == "table" and name == "diary_embedding":
        return False
    if type_ == "index" and name == "ix_diary_embedding_embedding_hnsw":
        return False
    return True


def run_migrations_offline() -> None:
    context.configure(
        url=settings.alembic_database_url,
        target_metadata=target_metadata,
        literal_binds=True,
        include_object=include_object,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    # 마이그레이션은 세션 풀러(또는 직접 연결)로: MIGRATION_DATABASE_URL이 있으면 그 주소, 없으면 DATABASE_URL
    if not settings.alembic_database_url:
        raise RuntimeError("DATABASE_URL이 비어 있습니다. 루트 .env를 확인하세요.")
    connectable = create_engine(settings.alembic_database_url, poolclass=pool.NullPool)
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            include_object=include_object,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
