@echo off
cd /d "%~dp0"
echo === Sejoura 2.0 - Cassandra + Redis ===
docker info >nul 2>nul
if errorlevel 1 (
 echo Docker Desktop n'est pas pret. Ouvrez Docker Desktop et relancez.
 pause
 exit /b 1
)
if not defined SEJOURA_PORT set SEJOURA_PORT=8080
docker compose up -d --build
if errorlevel 1 (
 echo Echec du demarrage. Consultez docker compose logs.
 pause
 exit /b 1
)
echo Attente du serveur NoSQL...
powershell -NoProfile -Command "$url='http://127.0.0.1:'+ $env:SEJOURA_PORT; $deadline=(Get-Date).AddMinutes(12); while((Get-Date) -lt $deadline) { try { $h=Invoke-RestMethod ($url+'/api/health') -TimeoutSec 6; if($h.mode -eq 'nosql' -and $h.database_ok -and $h.cache_ok){Write-Host 'Cassandra et Redis actifs.'; Start-Process $url; exit 0} } catch {}; Start-Sleep 5 }; exit 1"
if errorlevel 1 (
 echo Demarrage non confirme. Consultez les logs:
 docker compose ps
 docker compose logs --tail=80 app
 pause
 exit /b 1
)
docker compose ps
echo Test reel: docker compose exec -T app python ops/verify_nosql.py --expect-rf 1
pause
