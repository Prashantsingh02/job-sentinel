@echo off
rem Finds job boards for the companies in config\find_list.txt. Sends nothing, saves nothing to GitHub.
setlocal EnableExtensions
title Job Sentinel - company finder
cd /d "%~dp0..\.."
echo [1/3] Getting the latest bot from GitHub...
git pull -q --rebase --autostash origin main
if errorlevel 1 ( echo Could not update from GitHub. & pause & exit /b 1 )
echo [2/3] Preparing Python...
if not exist ".venv\Scripts\python.exe" python -m venv .venv
".venv\Scripts\python.exe" -m pip install -q --disable-pip-version-check -r requirements.txt
if errorlevel 1 ( echo Installing Python packages failed. & pause & exit /b 1 )
echo [3/3] Searching (about 10-20 minutes for 50 companies)...
".venv\Scripts\python.exe" scripts\find_companies.py
echo.
echo Results are in finder_results.md in the repo folder. Tell Claude "finder done".
pause
