from fastapi import FastAPI

app = FastAPI(title="AI-Diary API")


@app.get("/")
def read_root() -> dict[str, str]:
    return {"message": "AI-Diary API is ready"}
