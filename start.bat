@echo off
rem WriteBetter server launcher (double-click to run)
cd /d "%~dp0"
title WriteBetter Server

where python >nul 2>nul
if errorlevel 1 (
  echo [ERROR] Python is not installed.
  echo         Install from https://www.python.org/downloads/
  echo         and check "Add python.exe to PATH" during setup.
  pause
  exit /b 1
)

python start.py
pause
