@echo off
cd /d "%~dp0"
echo Sejoura - Demonstration locale, sans Cassandra ni Redis
where py >nul 2>nul
if %errorlevel%==0 (
 py -3 -m app.server --mode demo
) else (
 python -m app.server --mode demo
)
pause
