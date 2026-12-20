@echo off
setlocal
cd /d "%~dp0" || exit /b 1
where py >nul 2>&1
if errorlevel 1 (
  echo Please install Python 3.11 x64 first. See AGENTS.md.
) else (
  py -3.11 -IB setup.py
)
pause
