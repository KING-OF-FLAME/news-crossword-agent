@echo off
rem Windows helper: run.bat train   (same words as python run.py ...)
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1
where py >nul 2>nul
if errorlevel 1 goto plain
py -3 run.py %*
exit /b %errorlevel%
:plain
python run.py %*
exit /b %errorlevel%
