@echo off
setlocal
cd /d "%~dp0" || exit /b 1
set "MODE=install"
if /I "%~1"=="update" set "MODE=update"
if /I "%~1"=="repair" set "MODE=repair"
set "PY=.tools\python\python.exe"
set "PROBE=import sys,platform,tkinter,venv,ssl;assert sys.version_info[:2]==(3,11) and platform.machine().lower()=='amd64' and sys.maxsize>2**32"
if /I "%~1"=="--check-runtime" goto bootstrap
if exist "%PY%" (
  "%PY%" -IB -c "%PROBE%" >nul 2>&1
  if not errorlevel 1 goto ready
)
py -3.11 -IB -c "%PROBE%" >nul 2>&1
if not errorlevel 1 goto installed
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -IB -c "%PROBE%" >nul 2>&1
  if not errorlevel 1 goto env
)
:bootstrap
echo Preparing live captions. Downloading a private runtime ^(49 MB^)...
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -NonInteractive -Command "$ErrorActionPreference='Stop'; if (-not [Environment]::Is64BitOperatingSystem) {throw 'Windows x64 required'}; $d=[IO.Directory]::CreateDirectory((Join-Path $pwd '.tools')); if ($d.Attributes -band [IO.FileAttributes]::ReparsePoint){throw 'Check runtime folder'}; $tmp=$d.CreateSubdirectory([guid]::NewGuid().ToString()); try { $f=Join-Path $tmp.FullName 'python.tgz'; $url='https://github.com/astral-sh/python-build-standalone/releases/download/20261215/cpython-3.11.18%%2B20261215-x86_64-pc-windows-msvc-install_only.tar.gz'; & (Join-Path $env:SystemRoot 'System32\curl.exe') -q --fail --location --proto '=https' --proto-redir '=https' --retry 2 --max-time 600 --progress-bar --output $f $url; if ($LASTEXITCODE -ne 0 -or (Get-FileHash -LiteralPath $f).Hash -ne '5a58e2f6b1dae96d8c6494b9d6452ef428498a6513a6097a157a6569f7aeb489'){throw 'Runtime download verification failed'}; & (Join-Path $env:SystemRoot 'System32\tar.exe') -xzf $f -C $tmp.FullName; if ($LASTEXITCODE -ne 0) {throw 'Extraction failed'}; $out=Join-Path $d.FullName 'python'; if(Test-Path -LiteralPath $out){Rename-Item -LiteralPath $out -NewName ('old-python-'+[guid]::NewGuid())}; Move-Item -LiteralPath (Join-Path $tmp.FullName 'python') -Destination $out } finally {$tmp.Delete($true)}"
if errorlevel 1 goto fail
:ready
if /I "%~1"=="--check-runtime" (
  "%PY%" -IB -c "import tkinter as tk,venv,ssl,sys;assert sys.version_info[:2]==(3,11);w=tk.Tk();w.withdraw();w.update();w.destroy()"
  if errorlevel 1 exit /b 1
  exit /b 0
)
"%PY%" -IB -X utf8 setup.py --wizard %MODE%
goto result
:env
".venv\Scripts\python.exe" -IB -X utf8 setup.py --wizard %MODE%
goto result
:installed
py -3.11 -IB -X utf8 setup.py --wizard %MODE%
:result
if not errorlevel 1 exit /b 0
:fail
echo Setup could not finish. Extract the zip, check your connection and open Windows.cmd again.
pause
exit /b 1
