@echo off
cd /d "%~dp0"
echo === Sejoura - validation REELLE de la haute disponibilite ===
echo Le test stoppe temporairement un Cassandra, un Sentinel et le primaire Redis.
echo Le script redemarre chaque service et ne supprime aucun volume.
echo Demarrez le cluster corrige avant ce test. Voir DEMARRAGE_CORRIGE.md.
where py >nul 2>nul
if errorlevel 1 (
  python ops\ha_drill.py
) else (
  py -3 ops\ha_drill.py
)
set "RC=%ERRORLEVEL%"
echo.
if "%RC%"=="0" (
  echo HA VALIDATION PASS - consultez docs\ha_validation_result.json
) else (
  echo HA VALIDATION FAILED - consultez les messages et docs\ha_validation_result.json
)
pause
exit /b %RC%
