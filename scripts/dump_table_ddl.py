"""지정한 테이블의 실제 구조(컬럼 타입, 제약조건, 인덱스)를 출력한다. DB를 읽기만 한다.
실행 (루트에서):  python scripts/dump_table_ddl.py diary_embedding friendships
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import create_engine, text  # noqa: E402

from backend.app.core.config import settings  # noqa: E402

COLUMNS = """
SELECT a.attname, format_type(a.atttypid, a.atttypmod), a.attnotnull, pg_get_expr(d.adbin, d.adrelid)
FROM pg_attribute a LEFT JOIN pg_attrdef d ON d.adrelid = a.attrelid AND d.adnum = a.attnum
WHERE a.attrelid = to_regclass(:t) AND a.attnum > 0 AND NOT a.attisdropped ORDER BY a.attnum
"""
CONSTRAINTS = "SELECT conname, pg_get_constraintdef(oid) FROM pg_constraint WHERE conrelid = to_regclass(:t) ORDER BY conname"
INDEXES = "SELECT indexname, indexdef FROM pg_indexes WHERE schemaname = 'public' AND tablename = :n ORDER BY indexname"
TRIGGERS = "SELECT tgname, pg_get_triggerdef(oid) FROM pg_trigger WHERE tgrelid = to_regclass(:t) AND NOT tgisinternal"


def main(tables: list[str]) -> None:
    engine = create_engine(settings.database_url)
    with engine.connect() as conn:
        ext = conn.execute(text("SELECT extname, extversion, extnamespace::regnamespace FROM pg_extension ORDER BY extname")).all()
        print("확장(extension):", [tuple(map(str, e)) for e in ext])
        for name in tables:
            t = f"public.{name}"
            print(f"\n===== {name} =====")
            for col, typ, notnull, default in conn.execute(text(COLUMNS), {"t": t}):
                print(f"  {col}: {typ}{' NOT NULL' if notnull else ''}{f' DEFAULT {default}' if default else ''}")
            print("  -- 제약조건")
            for row in conn.execute(text(CONSTRAINTS), {"t": t}):
                print("  ", *row)
            print("  -- 인덱스")
            for row in conn.execute(text(INDEXES), {"n": name}):
                print("  ", row[1])
            print("  -- 트리거")
            for row in conn.execute(text(TRIGGERS), {"t": t}):
                print("  ", row[1])


if __name__ == "__main__":
    main(sys.argv[1:] or ["diary_embedding", "friendships"])
