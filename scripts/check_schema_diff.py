"""공용 DB와 코드(모델)의 구조 차이를 출력한다. DB를 읽기만 하고 아무것도 바꾸지 않는다.

용도: 파일 없이 DB에만 적용된 마이그레이션(예: 0011)이 무엇을 바꿨는지 추적.
실행 (루트에서):  python scripts/check_schema_diff.py
비밀값(DB 주소·비밀번호)은 출력하지 않는다.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from alembic.autogenerate import compare_metadata  # noqa: E402
from alembic.migration import MigrationContext  # noqa: E402
from sqlalchemy import create_engine, inspect, text  # noqa: E402

import backend.app.models  # noqa: E402,F401  (모든 모델 등록)
from backend.app.core.config import settings  # noqa: E402
from backend.app.core.database import Base  # noqa: E402


def include_object(obj, name, type_, reflected, compare_to):
    # backend/migrations/env.py 의 include_object와 같은 규칙
    if type_ == "table" and obj.schema not in (None, "public"):
        return False
    if type_ == "foreign_key_constraint" and getattr(obj, "referred_table", None) is not None:
        if obj.referred_table.schema == "auth":
            return False
    if type_ == "foreign_key_constraint" and name == "fk_users_auth_users":
        return False
    if type_ == "index" and name in ("uq_friendships_pair", "ix_diary_analyses_keywords"):
        return False
    # diary_embedding(pgvector)은 아직 모델이 없다 (pgvector 패키지 필요). 모델이 생기기 전까지 비교에서 제외
    if type_ == "table" and name == "diary_embedding":
        return False
    if type_ == "index" and name == "ix_diary_embedding_embedding_hnsw":
        return False
    return True


def describe(op) -> str:
    """alembic diff 항목을 읽기 쉬운 한 줄로."""
    if isinstance(op, list):  # 컬럼 속성 변경은 리스트로 묶여 온다
        return "\n".join(describe(o) for o in op)
    kind = op[0]
    if kind in ("add_table", "remove_table"):
        return f"{kind}: {op[1].name}"
    if kind in ("add_column", "remove_column"):
        col = op[3]
        return f"{kind}: {op[2]}.{col.name} ({col.type}, nullable={col.nullable})"
    if kind.startswith("modify_"):
        # (kind, schema, table, column, info, old, new)
        return f"{kind}: {op[2]}.{op[3]}  DB={op[5]!r}  코드={op[6]!r}"
    if kind in ("add_index", "remove_index", "add_constraint", "remove_constraint", "add_fk", "remove_fk"):
        obj = op[1]
        table = getattr(getattr(obj, "table", None), "name", "") or getattr(obj, "parent", "")
        return f"{kind}: {getattr(obj, 'name', obj)} (table={table})"
    return repr(op)


def main() -> None:
    if not settings.database_url:
        print("DATABASE_URL이 비어 있습니다. 루트 .env를 확인하세요.")
        return
    engine = create_engine(settings.database_url)
    with engine.connect() as conn:
        version = conn.execute(text("select version_num from alembic_version")).scalars().all()
        print("DB 마이그레이션 버전:", version)

        print("\n=== DB의 public 테이블과 컬럼 ===")
        insp = inspect(conn)
        model_tables = set(Base.metadata.tables)
        for table in sorted(insp.get_table_names(schema="public")):
            mark = "" if table in model_tables or table == "alembic_version" else "   <-- 모델에 없음"
            cols = ", ".join(c["name"] for c in insp.get_columns(table, schema="public"))
            print(f"- {table}{mark}\n    {cols}")

        print("\n=== DB와 모델의 차이 (DB 기준: remove=DB에만 있음, add=모델에만 있음) ===")
        ctx = MigrationContext.configure(
            conn, opts={"include_object": include_object, "compare_type": True}
        )
        diffs = compare_metadata(ctx, Base.metadata)
        if not diffs:
            print("차이 없음")
        for d in diffs:
            print(describe(d))


if __name__ == "__main__":
    main()
