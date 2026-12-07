@echo off
chcp 65001 > nul
REM 백엔드 준비: 패키지 설치 + DB 마이그레이션. 프로젝트 루트 기준으로 실행된다.
cd /d "%~dp0.."

if not exist .env (
  echo [ERROR] .env not found. Copy .env.example to .env and fill in the values.
  pause
  exit /b 1
)
findstr /c:"PASTE_SESSION_POOLER_URL_HERE" .env > nul
if %errorlevel%==0 (
  echo [ERROR] DATABASE_URL in .env is still the placeholder. Paste your Supabase Session pooler URL.
  pause
  exit /b 1
)
if not exist .venv\Scripts\activate.bat (
  echo [ERROR] .venv not found. Create the virtual environment in PyCharm first.
  pause
  exit /b 1
)

call .venv\Scripts\activate.bat
echo.
echo === 1/2 Installing packages ===
python -m pip install -r requirements.txt
if errorlevel 1 (
  echo [ERROR] pip install failed. See the messages above.
  pause
  exit /b 1
)
echo.
echo === 2/2 Running DB migration (alembic upgrade head) ===
alembic upgrade head
if errorlevel 1 (
  echo [ERROR] Migration failed. Check DATABASE_URL in .env.
  pause
  exit /b 1
)
echo.
echo === Done. Next: run scripts\run_backend.bat ===
pause
