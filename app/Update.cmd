@echo off
setlocal
cd /d "%~dp0" || exit /b 1
py -3.11 -IB update.py
pause
