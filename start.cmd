@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    python -m venv .venv || goto failed
)
".venv\Scripts\python.exe" -c "import fastapi, uvicorn, lunar_python, httpx" >nul 2>&1
if errorlevel 1 (
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto failed
)
if not exist "dist\index.html" (
    call npm.cmd ci || goto failed
    call npm.cmd run build || goto failed
)
echo Lucky Seven - http://127.0.0.1:8765
echo Press Ctrl+C to stop.
".venv\Scripts\python.exe" -m uvicorn backend.main:app --host 127.0.0.1 --port 8765
if errorlevel 1 goto failed
exit /b 0
:failed
echo Check the output above and README.md. If port 8765 is in use, try opening the local URL.
pause
exit /b 1
