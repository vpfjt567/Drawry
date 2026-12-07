from fastapi import FastAPI
from backend.app.api.diary import router as diary_router

app = FastAPI(title="AI-Diary API")
app.include_router(diary_router)

@app.get("/")
def read_root() -> dict[str, str]:
    return {"message": "AI-Diary API is ready"}
