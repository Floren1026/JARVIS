@echo off
cd /d "%~dp0"
if not exist ".runtime\client-libs\PySide6" (
  echo Run install-client.ps1 first.
  pause
  exit /b 1
)
if /i "%~1"=="debug" goto debug
if exist "JARVIS.exe" (
  start "" "%~dp0JARVIS.exe"
  exit /b
)
echo JARVIS.exe not found. Run build-launcher.ps1 for windowless startup.
:debug
".runtime\hermes-runtime\Scripts\python.exe" -X utf8 -m jarvis.ui.desktop
if errorlevel 1 pause
