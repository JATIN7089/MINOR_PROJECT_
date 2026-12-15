@echo off
setlocal EnableExtensions
cd /d "%~dp0"

echo.
echo  RAG AI - Local launcher
echo  =====================

if not defined RAG_LLM_PROVIDER set "RAG_LLM_PROVIDER=ollama"
if not defined OLLAMA_MODEL set "OLLAMA_MODEL=qwen2.5:3b"
if not defined OLLAMA_BASE_URL set "OLLAMA_BASE_URL=http://127.0.0.1:11434"
set "VENV_PY=%CD%\.venv\Scripts\python.exe"

where py >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Python launcher 'py' not found. Install Python 3.11 or newer and enable Add Python to PATH.
    pause
    exit /b 1
)

if not exist "%VENV_PY%" (
    echo [1/3] Creating the app's virtual environment...
    py -3 -m venv .venv
    if errorlevel 1 (
        echo [ERROR] Could not create .venv. Check that Python 3.11 or newer is installed with venv support.
        pause
        exit /b 1
    )
    goto install_dependencies
)

echo [1/3] Reusing the app's virtual environment.
"%VENV_PY%" -c "import fastapi, uvicorn, multipart, pypdf, sklearn, joblib, httpx, dotenv" >nul 2>nul
if errorlevel 1 goto install_dependencies
goto check_ollama_stage

:install_dependencies
echo [2/3] Installing Python dependencies (only needed on first run; requires internet)...
"%VENV_PY%" -m pip install -r requirements.txt
if errorlevel 1 (
    echo [ERROR] Dependency setup failed. Check your internet connection, then run run.bat again.
    pause
    exit /b 1
)

:check_ollama_stage
echo [3/3] Checking Ollama at %OLLAMA_BASE_URL% ...
call :check_ollama
if errorlevel 1 (
    where ollama >nul 2>nul
    if errorlevel 1 (
        echo [WARN] Ollama was not found. Starting the app anyway; chat will use extractive fallback until Ollama is installed and running.
    ) else (
        echo Ollama is installed but not responding; trying to start its local server...
        call :start_ollama_and_wait
        if errorlevel 1 (
            echo [WARN] Ollama did not become ready. The app will still start with extractive fallback; check Ollama and retry.
        ) else (
            goto ollama_ready
        )
    )
) else (
    goto ollama_ready
)

goto start_app

:ollama_ready
echo Ollama is reachable. Configured model: %OLLAMA_MODEL%
goto launch_app

:start_app
:launch_app
echo.
echo Starting RAG AI. Open http://127.0.0.1:8000 in your browser.
echo Keep this window open while using the app. Press Ctrl+C to stop it.
echo.
"%VENV_PY%" -m uvicorn app.main:app --host 127.0.0.1 --port 8000
if errorlevel 1 (
    echo.
    echo [ERROR] The app stopped unexpectedly. If port 8000 is busy, close the other app using it and try again.
    pause
)
exit /b

:start_ollama_and_wait
start "" /B ollama serve >nul 2>&1
set "WAIT_COUNT=0"
:wait_for_ollama
call :check_ollama
if not errorlevel 1 exit /b 0
set /a WAIT_COUNT+=1
if %WAIT_COUNT% GEQ 15 exit /b 1
timeout /t 1 /nobreak >nul
goto wait_for_ollama

:check_ollama
"%VENV_PY%" -c "import urllib.request; urllib.request.urlopen('%OLLAMA_BASE_URL%/api/tags', timeout=2).read()" >nul 2>nul
exit /b %errorlevel%
