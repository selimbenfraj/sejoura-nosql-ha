@echo off
cd /d "%~dp0"
echo === Test reel Cassandra + Redis ===
docker compose exec -T app python ops/verify_nosql.py --expect-rf 1
if errorlevel 1 (
 echo Le test reel a echoue. Consultez les messages et docker compose logs app.
 pause
 exit /b 1
)
pause
