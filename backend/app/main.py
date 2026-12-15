from fastapi import FastAPI
from backend.app.api.diary import router as diary_router
from backend.app.api.chat import router as chat_router
from backend.app.api.theme import router as theme_router
from fastapi.middleware.cors import CORSMiddleware
from backend.app.api import auth_naver, diaries, fonts, friends, health, notifications, themes, users, weekly_comics
from backend.app.core.config import settings
from backend.app.core.errors import register_error_handlers

app = FastAPI(title="AI-Diary API")
app.include_router(diary_router)
app.include_router(chat_router, prefix="/api/v1")

# 프론트엔드(Vite) 주소에서 오는 요청 허용 — 주소는 .env의 CORS_ORIGINS로 관리
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 에러 응답 형식 통일: {"error": {"code": "...", "message": "..."}}
register_error_handlers(app)

# 모든 API는 /api/v1 아래에 둔다
app.include_router(health.router, prefix="/api/v1")
app.include_router(users.router, prefix="/api/v1")
app.include_router(auth_naver.router, prefix="/api/v1")
app.include_router(diaries.router, prefix="/api/v1")
app.include_router(friends.router, prefix="/api/v1")
app.include_router(friends.search_router, prefix="/api/v1")
app.include_router(notifications.router, prefix="/api/v1")
app.include_router(themes.router, prefix="/api/v1")
app.include_router(fonts.router, prefix="/api/v1")
app.include_router(theme_router, prefix="/api/v1")
app.include_router(weekly_comics.router, prefix="/api/v1")
app.include_router(weekly_comics.friend_router, prefix="/api/v1")


@app.get("/")
def read_root() -> dict[str, str]:
    return {"message": "AI-Diary API is ready"}
