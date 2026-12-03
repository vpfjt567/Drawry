"""환경 변수 설정. 값은 루트의 .env 에서 읽어 오며, 코드에 비밀값을 직접 쓰지 않는다."""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # 서버는 루트에서 실행하므로(.venv, requirements.txt와 같은 위치) 루트의 .env를 읽는다
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = "development"
    use_mock_image: bool = True  # 개발 중 비용 방지를 위해 기본값 True
    daily_image_limit: int = 3
    cors_origins: str = "http://localhost:5173"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


settings = Settings()
