@echo off
chcp 65001 >nul
title Antigravity Recovery Console
color 09
cls

echo ========================================================================
echo   ANTIGRAVITY RECOVERY CONSOLE ^& DASHBOARD
echo ========================================================================
echo.
echo   Opening web recovery console at http://localhost:4999 ...
echo   Your default web browser will open automatically.
echo.
echo   Keep this window open while using the dashboard.
echo   Press Ctrl+C in this window when you wish to stop the dashboard server.
echo.
echo ========================================================================
echo.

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
    echo Please install Python 3.10+ from https://www.python.org/downloads/
    echo.
    pause
    exit /b 1
)

set "DASHBOARD_PATH=%~dp0dashboard.py"
if not exist "%DASHBOARD_PATH%" (
    if exist "E:\antigravity-chat-recover\dashboard.py" set "DASHBOARD_PATH=E:\antigravity-chat-recover\dashboard.py"
    if exist "E:\ag-chat-recover\dashboard.py" set "DASHBOARD_PATH=E:\ag-chat-recover\dashboard.py"
)
%PY_CMD% "%DASHBOARD_PATH%"
pause
