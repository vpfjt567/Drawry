"""공용 DB(public 스키마) 테이블 점검표를 출력한다. DB를 읽기만 하고 아무것도 바꾸지 않는다.

확인하는 것
  - 테이블마다: 행 수, 코드(모델)에 있는지, RLS 켜짐 여부, 정책 수, 크기
  - 코드에는 있는데 DB에 없는 테이블 / DB에만 있는 테이블
  - 외래키(FK) 컬럼인데 인덱스가 없는 곳 (조회·삭제가 느려질 수 있음)
  - Alembic 버전, 0행 테이블
일기 본문·사용자 정보 같은 데이터 내용은 출력하지 않는다 (개수와 이름만).

실행 (루트에서):  python scripts/audit_db_tables.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import create_engine, text  # noqa: E402

import backend.app.models  # noqa: E402,F401  (모든 모델 등록)
from backend.app.core.config import settings  # noqa: E402
from backend.app.core.database import Base  # noqa: E402

TABLES = text(
    """
    SELECT c.relname AS name,
           c.relrowsecurity AS rls,
           (SELECT count(*) FROM pg_policies p WHERE p.schemaname = 'public' AND p.tablename = c.relname) AS policies,
           pg_size_pretty(pg_total_relation_size(c.oid)) AS size
    FROM pg_class c
    JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname = 'public' AND c.relkind = 'r'
    ORDER BY c.relname
    """
)

# 외래키 컬럼 중 그 컬럼으로 시작하는 인덱스가 없는 것
FK_WITHOUT_INDEX = text(
    """
    SELECT con.conrelid::regclass::text AS table_name,
           a.attname AS column_name,
           con.confrelid::regclass::text AS ref_table
    FROM pg_constraint con
    JOIN pg_attribute a ON a.attrelid = con.conrelid AND a.attnum = con.conkey[1]
    JOIN pg_namespace n ON n.oid = (SELECT relnamespace FROM pg_class WHERE oid = con.conrelid)
    WHERE con.contype = 'f' AND n.nspname = 'public'
      AND NOT EXISTS (
        SELECT 1 FROM pg_index i
        WHERE i.indrelid = con.conrelid AND i.indkey[0] = con.conkey[1]
      )
    ORDER BY 1, 2
    """
)


def main() -> None:
    url = settings.alembic_database_url  # 세션 풀러(5432) 주소가 있으면 그쪽으로
    if not url:
        print("DATABASE_URL이 비어 있습니다. 루트 .env를 확인하세요.")
        return
    engine = create_engine(url)
    model_tables = set(Base.metadata.tables)

    with engine.connect() as conn:
        version = conn.execute(text("SELECT version_num FROM alembic_version")).scalar()
        rows = conn.execute(TABLES).mappings().all()
        db_tables = {row["name"] for row in rows}

        print(f"Alembic 버전: {version}")
        print(f"\n테이블 {len(rows)}개 (public 스키마)")
        print(f"{'테이블':32} {'행 수':>7}  {'코드':4} {'RLS':4} {'정책':>4}  크기")
        for row in rows:
            name = row["name"]
            count = conn.execute(text(f'SELECT count(*) FROM public."{name}"')).scalar()
            in_code = "O" if name in model_tables else ("-" if name == "alembic_version" else "X")
            print(
                f"{name:32} {count:>7}  {in_code:4} {'켜짐' if row['rls'] else '꺼짐':4} {row['policies']:>4}  {row['size']}"
            )

        missing_in_db = sorted(model_tables - db_tables)
        only_in_db = sorted(db_tables - model_tables - {"alembic_version"})
        print("\n코드에는 있는데 DB에 없는 테이블:", ", ".join(missing_in_db) or "없음")
        print("DB에만 있는 테이블 (모델 없음):", ", ".join(only_in_db) or "없음")

        fk_rows = conn.execute(FK_WITHOUT_INDEX).mappings().all()
        print(f"\n인덱스 없는 외래키 컬럼: {len(fk_rows)}개")
        for fk in fk_rows:
            print(f"  - {fk['table_name']}.{fk['column_name']} → {fk['ref_table']}")

    print("\n(구조 차이 상세는 python scripts/check_schema_diff.py)")


if __name__ == "__main__":
    main()
