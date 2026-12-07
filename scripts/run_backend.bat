@echo off
chcp 65001 > nul
REM 백엔드 개발 서버 실행 (http://localhost:8000, 문서: /docs). 끄려면 Ctrl+C
cd /d "%~dp0.."
call .venv\Scripts\activate.bat
uvicorn backend.app.main:app --reload
pause
