@echo off
cd /d "%~dp0"
echo === Sejoura 2.0 - Cassandra RF=3 + Redis Sentinel ===
docker info >nul 2>nul
if errorlevel 1 (
 echo Docker Desktop doit etre demarre.
 pause
 exit /b 1
)
if not defined SEJOURA_PORT set SEJOURA_PORT=8085
echo Nouvelle installation uniquement. Pour un cluster deja existant : py -3 ops/upgrade_ha.py
echo Assurez-vous que le profil simple n'utilise pas le meme port.
docker compose -f compose.ha.yaml up -d --build
if errorlevel 1 (
 echo Echec du cluster. Consultez docker compose -f compose.ha.yaml logs.
 pause
 exit /b 1
)
powershell -NoProfile -Command "$url='http://127.0.0.1:'+ $env:SEJOURA_PORT; $deadline=(Get-Date).AddMinutes(15); while((Get-Date) -lt $deadline) { try { $h=Invoke-RestMethod ($url+'/api/health') -TimeoutSec 6; if($h.mode -eq 'nosql' -and $h.replication_factor -eq 3 -and $h.database_ok -and $h.cache_ok){Write-Host 'Cluster actif.'; Start-Process $url; exit 0} } catch {}; Start-Sleep 6 }; exit 1"
if errorlevel 1 (
 docker compose -f compose.ha.yaml ps
 docker compose -f compose.ha.yaml logs --tail=80 app
 pause
 exit /b 1
)
docker compose -f compose.ha.yaml ps
echo Test reel: docker compose -f compose.ha.yaml exec -T app python ops/verify_nosql.py --expect-rf 3
pause
