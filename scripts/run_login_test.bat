@echo off
chcp 65001 > nul
REM 로그인 테스트 페이지 서버 (http://localhost:5173/login_test.html). 끄려면 Ctrl+C
cd /d "%~dp0.."
start "" http://localhost:5173/login_test.html
python -m http.server 5173 --bind localhost --directory backend/tools
pause
