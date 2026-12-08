@echo off
rem Finds which job system each company in config\detect_list.txt uses. Sends nothing, saves nothing to GitHub.
setlocal EnableExtensions
title Job Sentinel - job system detection
cd /d "%~dp0..\.."
echo [1/3] Getting the latest bot from GitHub...
git pull -q --rebase --autostash origin main
if errorlevel 1 ( echo Could not update from GitHub. & pause & exit /b 1 )
echo [2/3] Preparing Python...
if not exist ".venv\Scripts\python.exe" python -m venv .venv
".venv\Scripts\python.exe" -m pip install -q --disable-pip-version-check -r requirements.txt
if errorlevel 1 ( echo Installing Python packages failed. & pause & exit /b 1 )
echo [3/3] Checking careers pages (a few minutes)...
".venv\Scripts\python.exe" scripts\detect_systems.py
pause
