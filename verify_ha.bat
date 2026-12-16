@echo off
cd /d "%~dp0"
docker compose -f compose.ha.yaml exec -T app python ops/verify_nosql.py --expect-rf 3
if errorlevel 1 (
 echo Le test du cluster a echoue.
 pause
 exit /b 1
)
pause
