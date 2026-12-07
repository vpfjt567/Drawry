from sqlalchemy import text
from backend.app.core.database import engine

if engine is None:
    raise SystemExit("DATABASE_URL이 비어 있습니다. 루트 .env를 확인하세요.")

try:
    with engine.connect() as conn:
        result = conn.execute(text("SELECT 1")).scalar_one()
        print(f"DB 연결 성공: SELECT {result}")
except Exception as e:
    # 접속 URL이나 비밀번호는 출력하지 않도록 예외 메시지는 생략
    print(f"DB 연결 실패: {type(e).__name__}")