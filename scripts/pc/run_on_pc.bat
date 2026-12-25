@echo off
setlocal EnableExtensions
title Job Sentinel - PC run
rem Scans the companies GitHub's servers can't reach (all Workday companies, plus any
rem company marked "runner: pc"), sends new jobs to Telegram, then saves the bot's
rem memory back to GitHub so the GitHub runs never repeat those jobs.
rem Double-click to run. "validate_on_pc.bat" tests new companies instead.
cd /d "%~dp0..\.."

echo [1/4] Getting the latest bot and memory from GitHub...
git pull -q --rebase --autostash origin main
if errorlevel 1 ( echo Could not update from GitHub. Nothing was run. & pause & exit /b 1 )

echo [2/4] Preparing Python (the first time takes a minute or two)...
if not exist ".venv\Scripts\python.exe" python -m venv .venv
if not exist ".venv\Scripts\python.exe" ( echo Could not create the Python environment. & pause & exit /b 1 )
".venv\Scripts\python.exe" -m pip install -q --disable-pip-version-check -r requirements.txt
if errorlevel 1 ( echo Installing Python packages failed. & pause & exit /b 1 )

if /i "%~1"=="validate" goto validate

rem Telegram settings file, first one found wins (never inside the repo folder: the repo is public):
rem   1. X:\job-sentinel-secrets\   2. X:\job-sentinel-private\ (old place)   3. the folder that contains the repo   4. your Windows user folder
set "SECRETS="
for %%P in ("%~d0\job-sentinel-secrets\job-sentinel-secrets.txt" "%~d0\job-sentinel-private\job-sentinel-secrets.txt" "%~dp0..\..\..\job-sentinel-secrets.txt" "%USERPROFILE%\job-sentinel-secrets.txt") do if not defined SECRETS if exist "%%~P" set "SECRETS=%%~fP"
if not defined SECRETS (
  echo Missing file job-sentinel-secrets.txt. Put it in %~d0\job-sentinel-secrets\
  echo Create it in Notepad with two lines:
  echo   TELEGRAM_BOT_TOKEN=your-token
  echo   TELEGRAM_CHAT_ID=your-chat-id
  pause & exit /b 1
)
echo Using Telegram settings from %SECRETS%
for /f "usebackq eol=# tokens=1,* delims==" %%A in ("%SECRETS%") do set "%%A=%%B"

echo [3/4] Scanning (can take 10-30 minutes; keep the PC awake and online)...
".venv\Scripts\python.exe" -m src.main --where pc
set "SCAN_RC=%ERRORLEVEL%"

echo [4/4] Saving the bot's memory to GitHub...
for %%F in (state\seen_jobs.json state\sent_log.jsonl state\health.json state\last_digest.txt state\workday_facets.json state\oracle_facets.json state\last_pc_run.txt state\pc_first_look.json tracker.xlsx docs\index.html) do if exist "%%F" git add "%%F"
git diff --cached --quiet
if not errorlevel 1 ( echo No changes to save. & goto done )
rem Merge GitHub's saved state with this PC's instead of overwriting it (see .gitattributes).
git config merge.jobsentinel-state.name "Job Sentinel state merge"
git config merge.jobsentinel-state.driver ".venv/Scripts/python.exe scripts/merge_state.py %%O %%A %%B %%P"
git commit -q -m "chore: update bot state from PC [skip ci]"
set /a TRY=0
:push
set /a TRY+=1
git pull -q --rebase -X theirs --autostash origin main
if errorlevel 1 ( git rebase --abort 2>nul & goto pushfail )
git push -q origin HEAD:main
if errorlevel 1 goto pushfail
goto saved
:pushfail
if %TRY% GEQ 3 ( echo ERROR: could not save to GitHub. Fix the error above, then double-click this file again. & pause & exit /b 1 )
timeout /t 10 /nobreak >nul
goto push
:saved
rem Only claim success if GitHub really has this PC's commits.
set "AHEAD=?"
git fetch -q origin
for /f %%N in ('git rev-list --count origin/main..HEAD') do set "AHEAD=%%N"
if not "%AHEAD%"=="0" ( echo ERROR: GitHub does not have this run's results yet. Fix the error above, then run this file again. & pause & exit /b 1 )
echo Saved to GitHub.
:done
if not "%SCAN_RC%"=="0" echo NOTE: the scan reported problems (code %SCAN_RC%); see the messages above.
echo Finished. You can close this window.
pause
exit /b %SCAN_RC%

:validate
echo [3/3] Testing all companies in config\candidates.yaml (sends nothing, saves nothing)...
".venv\Scripts\python.exe" scripts\validate_companies.py --candidates
echo.
echo Select all the text above, copy it and paste it into the chat with Claude.
pause
exit /b 0
