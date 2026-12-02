@echo off
cd /d "%~dp0..\.."
py -3.12 -c "import sys" >nul 2>&1
if errorlevel 1 (
  py -3.11 -m exhibition.home_bootstrap %*
) else (
  py -3.12 -m exhibition.home_bootstrap %*
)
if errorlevel 1 pause
