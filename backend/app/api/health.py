"""서버 상태 확인용 API."""
from fastapi import APIRouter

from backend.app.core.config import settings

router = APIRouter(tags=["health"])


@router.get("/health")
async def health_check() -> dict:
    return {"status": "ok", "env": settings.app_env, "mock_image": settings.use_mock_image}
