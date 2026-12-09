@echo off
rem Shows WHY Workday companies show 0 postings (sends nothing, saves nothing to GitHub).
rem Add company names after the file name to check only those, or --all for every Workday company.
setlocal EnableExtensions
title Job Sentinel - Workday audit
cd /d "%~dp0..\.."
echo [1/3] Getting the latest bot from GitHub...
git pull -q --rebase --autostash origin main
if errorlevel 1 ( echo Could not update from GitHub. & pause & exit /b 1 )
echo [2/3] Preparing Python...
if not exist ".venv\Scripts\python.exe" python -m venv .venv
".venv\Scripts\python.exe" -m pip install -q --disable-pip-version-check -r requirements.txt
if errorlevel 1 ( echo Installing Python packages failed. & pause & exit /b 1 )
echo [3/3] Auditing Workday companies...
".venv\Scripts\python.exe" scripts\audit_workday.py %*
echo Tell Claude "audit done" - it reads audit_results.md itself.
pause
