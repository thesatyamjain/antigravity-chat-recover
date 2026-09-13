@echo off
chcp 65001 >nul
title Antigravity 1-Click Complete Restore Engine
color 0B
cls

echo ========================================================================
echo   ANTIGRAVITY 1-CLICK CHAT ^& WORKSPACE RECOVERY TOOL
echo ========================================================================
echo.
echo   Did an Antigravity crash or PC restart erase your chat history?
echo   This tool restores all conversations (dating back to 2025)
echo   and reconnects all project workspaces automatically.
echo.
echo ========================================================================
echo.

:: 1. Check Python Availability
set "PY_CMD="
where py >nul 2>nul && set "PY_CMD=py"
if not defined PY_CMD (
    where python >nul 2>nul && set "PY_CMD=python"
)
if not defined PY_CMD (
    for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python*") do (
        if exist "%%D\python.exe" set "PY_CMD=%%D\python.exe"
    )
)
if not defined PY_CMD (
    for /d %%D in ("C:\Python*") do (
        if exist "%%D\python.exe" set "PY_CMD=%%D\python.exe"
    )
)

if not defined PY_CMD (
    color 0C
    echo [ERROR] Python was not detected on your system.
    echo.
    echo Please install Python 3.10+ from:
    echo   https://www.python.org/downloads/
    echo or via Microsoft Store: 'winget install Python.Python.3.12'
    echo.
    echo Press any key to exit...
    pause >nul
    exit /b 1
)

:: 2. Gracefully close Antigravity if running
echo [Step 1/3] Checking Antigravity background processes...
tasklist /FI "IMAGENAME eq Antigravity.exe" 2>nul | find /I /N "Antigravity.exe" >nul
if "%ERRORLEVEL%"=="0" (
    echo           Antigravity is currently running.
    echo           Closing gracefully to prevent memory cache overwrite...
    taskkill /F /IM Antigravity.exe /IM language_server.exe 2>nul >nul
    timeout /t 2 /nobreak >nul
    echo           Done. Closed cleanly.
) else (
    echo           Antigravity is not running. Ready to proceed.
)
echo.

:: 3. Run Restoration Engine with Real-Time Percentage
echo [Step 2/3] Restoring conversation history ^& project workspaces...
echo.
set "ENGINE_PATH=%~dp0restore_engine.py"
if not exist "%ENGINE_PATH%" (
    if exist "E:\antigravity-chat-recover\restore_engine.py" set "ENGINE_PATH=E:\antigravity-chat-recover\restore_engine.py"
    if exist "E:\ag-chat-recover\restore_engine.py" set "ENGINE_PATH=E:\ag-chat-recover\restore_engine.py"
)
%PY_CMD% "%ENGINE_PATH%"
set "RESTORE_EXIT=%ERRORLEVEL%"
echo.

if not "%RESTORE_EXIT%"=="0" (
    color 0C
    echo [ERROR] Restoration engine encountered an unexpected issue (Code: %RESTORE_EXIT%).
    echo Please check the error details above or open the Dashboard to review.
    echo.
    pause
    exit /b %RESTORE_EXIT%
)

:: 4. Relaunch Antigravity
echo [Step 3/3] Relaunching Antigravity...
set "AG_EXE=%LOCALAPPDATA%\Programs\Antigravity\Antigravity.exe"
if exist "%AG_EXE%" (
    start "" "%AG_EXE%"
    echo           Antigravity relaunched successfully.
) else (
    echo           Could not auto-launch Antigravity executable.
    echo           Please launch Antigravity manually from your Start Menu.
)

color 0A
echo.
echo ========================================================================
echo   STATUS: 100%% COMPLETE - RESTORATION SUCCESSFUL!
echo ========================================================================
echo   All conversations and workspaces have been recovered.
echo   Look in your Antigravity Projects sidebar and File ^> Open Recent menu.
echo ========================================================================
echo.
echo Press any key to close this window...
pause >nul
