
# Python 3.12 기반 이미지
FROM python:3.12-slim

# Python 실행 환경 설정
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PIP_DISABLE_PIP_VERSION_CHECK=1

# 컨테이너 작업 폴더
WORKDIR /app

# Python 패키지 빌드에 필요한 시스템 도구 설치
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Python 패키지 설치
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt

# Backend 코드 복사
COPY backend ./backend

# 공용 정적 파일 복사
COPY static ./static

# 서버 포트
EXPOSE 8000

# Render에서 전달하는 PORT 환경변수 사용
CMD ["sh", "-c", "uvicorn backend.app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]

