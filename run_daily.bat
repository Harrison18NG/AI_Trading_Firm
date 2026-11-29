@echo off
REM Morning routine for the AI trading firm. Schedule this with Windows Task Scheduler.
REM It only syncs fills, runs Research + Risk and writes the daily report.
REM It NEVER approves or sends trades: you still do that in the app.
cd /d "%~dp0"
if not exist logs mkdir logs
if exist ".venv\Scripts\python.exe" (set PY=.venv\Scripts\python.exe) else (set PY=python)
"%PY%" main.py daily >> "logs\daily.log" 2>&1
