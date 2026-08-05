@echo off
setlocal
title Champions Damage Calculator

cd /d "%~dp0"

powershell -NoProfile -Command "try { $null = Invoke-WebRequest -UseBasicParsing -TimeoutSec 1 'http://127.0.0.1:8765/api/state'; exit 0 } catch { exit 1 }" >nul 2>nul
if not errorlevel 1 (
  echo The tool is already running. Opening the browser...
  start "" "http://127.0.0.1:8765/"
  exit /b 0
)

set "CHAMPIONS_PYTHON="
where python >nul 2>nul
if not errorlevel 1 set "CHAMPIONS_PYTHON=python"

if not defined CHAMPIONS_PYTHON if exist ".venv\Scripts\python.exe" set "CHAMPIONS_PYTHON=.venv\Scripts\python.exe"

if not defined CHAMPIONS_PYTHON (
  where py >nul 2>nul
  if not errorlevel 1 set "CHAMPIONS_PYTHON=py -3"
)

if not defined CHAMPIONS_PYTHON (
  echo Python was not found.
  echo Install Python and enable "Add Python to PATH".
  echo.
  pause
  exit /b 1
)

echo Starting Champions Damage Calculator...
echo If the browser does not open, use this URL:
echo http://127.0.0.1:8765/
echo.
echo Keep this window open while using the tool.
echo.

%CHAMPIONS_PYTHON% start_web.py

if errorlevel 1 (
  echo.
  echo The tool failed to start.
  echo Check the error message shown above.
  pause
)

endlocal
