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

set "SECRETS=%USERPROFILE%\job-sentinel-secrets.txt"
if not exist "%SECRETS%" (
  echo Missing file: %SECRETS%
  echo Create it in Notepad with two lines:
  echo   TELEGRAM_BOT_TOKEN=your-token
  echo   TELEGRAM_CHAT_ID=your-chat-id
  pause & exit /b 1
)
for /f "usebackq eol=# tokens=1,* delims==" %%A in ("%SECRETS%") do set "%%A=%%B"

echo [3/4] Scanning (can take 10-30 minutes; keep the PC awake and online)...
".venv\Scripts\python.exe" -m src.main --where pc
set "SCAN_RC=%ERRORLEVEL%"

echo [4/4] Saving the bot's memory to GitHub...
for %%F in (state\seen_jobs.json state\sent_log.jsonl state\health.json state\last_digest.txt state\workday_facets.json state\last_pc_run.txt tracker.xlsx docs\index.html) do if exist "%%F" git add "%%F"
git diff --cached --quiet
if not errorlevel 1 ( echo No changes to save. & goto done )
git commit -q -m "chore: update bot state from PC [skip ci]"
set /a TRY=0
:push
set /a TRY+=1
git pull -q --rebase -X theirs --autostash origin main && git push -q origin HEAD:main && goto saved
git rebase --abort 2>nul
if %TRY% GEQ 3 ( echo ERROR: could not save to GitHub. Double-click this file again later. & pause & exit /b 1 )
timeout /t 10 /nobreak >nul
goto push
:saved
echo Saved to GitHub.
:done
if not "%SCAN_RC%"=="0" echo NOTE: the scan reported problems (code %SCAN_RC%); see the messages above.
echo Finished. You can close this window.
pause
exit /b %SCAN_RC%

:validate
echo [3/3] Testing PC companies in config\candidates.yaml (sends nothing, saves nothing)...
".venv\Scripts\python.exe" scripts\validate_companies.py --candidates --where pc
echo.
echo Select all the text above, copy it and paste it into the chat with Claude.
pause
exit /b 0
