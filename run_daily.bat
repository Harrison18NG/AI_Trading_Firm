@echo off
REM Morning routine for the AI trading firm. Schedule this with Windows Task Scheduler.
REM It only syncs fills, runs Research + Risk and writes the daily report.
REM It NEVER approves or sends trades: you still do that in the app.
REM Saturdays (Perth, after the US Friday close): weekly report, then rebuild the public track record
REM (docs\track-record). It is only pushed to GitHub if PUBLISH_AUTO_PUSH=true in .env (off by default).
cd /d "%~dp0"
if not exist logs mkdir logs
if exist ".venv\Scripts\python.exe" (set PY=.venv\Scripts\python.exe) else (set PY=python)
"%PY%" main.py daily >> "logs\daily.log" 2>&1
REM Daily pick: one stock that fits your research playbook; sent to Telegram/email only if DAILY_PICK_SEND=true
"%PY%" main.py daily-pick --auto >> "logs\daily.log" 2>&1
for /f %%d in ('powershell -NoProfile -Command "(Get-Date).DayOfWeek"') do set DOW=%%d
if /i "%DOW%"=="Saturday" (
    "%PY%" main.py report --weekly >> "logs\daily.log" 2>&1
    "%PY%" main.py publish --auto >> "logs\daily.log" 2>&1
)
