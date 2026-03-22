@echo off
setlocal enabledelayedexpansion

:: ============================================================================
::  rMoney — start.bat
::
::  Opens the backend and frontend in separate console windows.
::
::  Usage:
::    start.bat            — backend from source (uvicorn); version = backend\config.py APP_VERSION
::    start.bat --exe      — backend from packaged dist\rMoney-backend.exe (version frozen at build time)
::
::  Sidebar "v…" comes from GET /health. If it shows an old version:
::    - Close every "rMoney Backend" window; end tasks using port 8000; run start.bat again (no --exe).
::    - Or rebuild dist\rMoney-backend.exe after bumping APP_VERSION, then use --exe.
::
::  Requirements:
::    backend\  — Python venv at backend\.venv\ with requirements installed
::    frontends\app-full\  — node_modules installed (npm install)
::    Rust + cargo         — required by Tauri dev build (first run is slow)
:: ============================================================================

set ROOT=%~dp0
set BACKEND_SRC=%ROOT%backend
set FRONTEND_DIR=%ROOT%frontends\app-full
set EXE_PATH=%ROOT%dist\rMoney-backend.exe
set USE_EXE=0

:: ── Parse arguments ─────────────────────────────────────────────────────────
for %%A in (%*) do (
    if /i "%%A"=="--exe" set USE_EXE=1
)

echo.
echo  ██████╗ ███╗   ███╗ ██████╗ ███╗   ██╗███████╗██╗   ██╗
echo  ██╔══██╗████╗ ████║██╔═══██╗████╗  ██║██╔════╝╚██╗ ██╔╝
echo  ██████╔╝██╔████╔██║██║   ██║██╔██╗ ██║█████╗   ╚████╔╝
echo  ██╔══██╗██║╚██╔╝██║██║   ██║██║╚██╗██║██╔══╝    ╚██╔╝
echo  ██║  ██║██║ ╚═╝ ██║╚██████╔╝██║ ╚████║███████╗   ██║
echo  ╚═╝  ╚═╝╚═╝     ╚═╝ ╚═════╝ ╚═╝  ╚═══╝╚══════╝   ╚═╝
echo.

:: ── Pre-flight checks ───────────────────────────────────────────────────────
if %USE_EXE%==1 (
    if not exist "%EXE_PATH%" (
        echo  [ERROR] Packaged exe not found: %EXE_PATH%
        echo.
        echo  Build it first from the project root:
        echo    backend\.venv\Scripts\pyinstaller packaging\backend.spec --distpath dist
        echo.
        pause
        exit /b 1
    )
) else (
    if not exist "%BACKEND_SRC%\.venv\Scripts\uvicorn.exe" (
        echo  [ERROR] Backend venv not found: %BACKEND_SRC%\.venv\
        echo.
        echo  Set it up first:
        echo    cd backend
        echo    python -m venv .venv
        echo    .venv\Scripts\pip install -r requirements.txt
        echo.
        pause
        exit /b 1
    )
)

if not exist "%FRONTEND_DIR%\node_modules" (
    echo  [ERROR] node_modules not found in %FRONTEND_DIR%
    echo.
    echo  Install dependencies first:
    echo    cd frontends\app-full
    echo    npm install
    echo.
    pause
    exit /b 1
)

:: ── Start backend ────────────────────────────────────────────────────────────
if %USE_EXE%==1 (
    echo  [1/2] Starting backend  ^(packaged exe^)
    start "rMoney Backend" cmd /k "color 0A && echo. && echo  rMoney Backend  [packaged] && echo  http://127.0.0.1:8000 && echo. && "%EXE_PATH%""
) else (
    echo  [1/2] Starting backend  ^(uvicorn from source^)
    start "rMoney Backend" cmd /k "color 0A && cd /d "%BACKEND_SRC%" && echo. && echo  rMoney Backend  [source / uvicorn] && echo  http://127.0.0.1:8000 && echo  API docs: http://127.0.0.1:8000/docs && echo. && .venv\Scripts\python.exe print_app_version.py && echo. && .venv\Scripts\uvicorn.exe main:app --host 127.0.0.1 --port 8000"
)

:: Give the backend a few seconds to initialise before Tauri tries to connect.
timeout /t 4 /nobreak > nul

:: ── Start frontend ───────────────────────────────────────────────────────────
echo  [2/2] Starting frontend ^(npm run tauri dev^)
start "rMoney Frontend" cmd /k "color 0B && cd /d "%FRONTEND_DIR%" && echo. && echo  rMoney Frontend  [Tauri dev] && echo  NOTE: First Rust compile can take several minutes. && echo. && npm run tauri dev"

echo.
echo  ┌─────────────────────────────────────────────────────┐
echo  │  Both processes started in separate windows.        │
echo  │                                                     │
echo  │  Backend:   http://127.0.0.1:8000                  │
echo  │  API docs:  http://127.0.0.1:8000/docs             │
echo  │                                                     │
echo  │  The Tauri window appears after Rust compilation.  │
echo  │  Subsequent starts are much faster.                │
echo  │                                                     │
echo  │  Close those two windows to stop the app.          │
echo  └─────────────────────────────────────────────────────┘
echo.

endlocal
