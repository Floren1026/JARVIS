@echo off
setlocal
cd /d "%~dp0"
if not exist ".runtime\hermes-runtime\Scripts\python.exe" (
  echo Run install-hermes.ps1 first.
  pause
  exit /b 1
)
".runtime\hermes-runtime\Scripts\python.exe" -X utf8 -m jarvis.cli
if errorlevel 1 pause
