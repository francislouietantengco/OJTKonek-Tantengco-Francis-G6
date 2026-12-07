@echo off
REM ISS-01: run daily with Windows Task Scheduler so expired postings close even when nobody
REM opens the site. Example (run once in a terminal from the project folder):
REM   schtasks /Create /SC DAILY /ST 00:05 /TN "OJTKonek close expired postings" /TR "\"%CD%\scripts\close_expired_postings.bat\""
REM On Linux/macOS use cron instead:
REM   5 0 * * * cd /path/to/project && venv/bin/python manage.py close_expired_postings
cd /d "%~dp0.."
call venv\Scripts\python.exe manage.py close_expired_postings >> close_expired_postings.log 2>&1
