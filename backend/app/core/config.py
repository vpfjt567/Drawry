"""환경 변수 설정. 값은 루트의 .env 에서 읽어 오며, 코드에 비밀값을 직접 쓰지 않는다."""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # 서버는 루트에서 실행하므로(.venv, requirements.txt와 같은 위치) 루트의 .env를 읽는다
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = "development"
    use_mock_image: bool = True  # 개발 중 비용 방지를 위해 기본값 True
    daily_image_limit: int = 300

    # --- 그림 생성 파이프라인 (목업 전환) ---
    use_mock_llm: bool = True  # True면 OpenAI 대신 가짜 분석 결과를 쓴다
    mock_image_url: str = "https://placehold.co/1024x1024/png?text=Drewary+Mock"
    mock_delay_seconds: float = 3.0  # 목업도 실제처럼 잠깐 기다리게 해서 폴링을 테스트한다
    image_job_stale_minutes: int = 10  # 이 시간 넘게 pending/processing이면 멈춘 작업으로 보고 재시도 허용
    cors_origins: str = "http://localhost:5173"

    # DB (Supabase Session pooler 주소, 드라이버 표시: postgresql+psycopg://...)
    # 트랜잭션 풀러(포트 6543) 주소를 쓰면 연결을 짧게 돌려 써서 동시 요청이 빨라진다 (db_pool_size를 함께 올릴 것)
    database_url: str = ""
    # 앱이 동시에 쓰는 DB 연결 수. 세션 풀러(5432)는 프로젝트 전체 15개 한도라 2, 트랜잭션 풀러(6543)면 10 정도
    db_pool_size: int = 2
    # alembic 마이그레이션 전용 주소 (비우면 database_url). 트랜잭션 풀러를 쓸 때 기존 세션 풀러(5432) 주소를 넣는다
    migration_database_url: str = ""

    @property
    def alembic_database_url(self) -> str:
        return self.migration_database_url or self.database_url

    # Supabase Auth (토큰 검증용). 예: https://<project-ref>.supabase.co
    supabase_url: str = ""
    # Storage 업로드 권한은 백엔드에서만 사용한다. 프론트엔드에 전달하지 않는다.
    supabase_service_role_key: str = ""
    supabase_storage_bucket: str = ""
    supabase_signed_url_ttl_seconds: int = 3600
    jwt_audience: str = "authenticated"

    # 네이버 로그인 앱 키 (회원 탈퇴 시 네이버 연결 해제에 사용). 백엔드 전용, 프론트에 전달하지 않는다
    naver_client_id: str = ""
    naver_client_secret: str = ""

    # 사용자별 Cloudflare API Token 암호화 키 (Fernet.generate_key()로 생성, 백엔드 전용)
    cloudflare_credentials_encryption_key: str = ""

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def jwt_issuer(self) -> str:
        # 토큰의 iss 값과 같아야 한다: https://<project-ref>.supabase.co/auth/v1
        return f"{self.supabase_url.rstrip('/')}/auth/v1"

    @property
    def jwks_url(self) -> str:
        # Supabase 공개 키 목록 (비대칭 서명 키 사용 시)
        return f"{self.jwt_issuer}/.well-known/jwks.json"


settings = Settings()
