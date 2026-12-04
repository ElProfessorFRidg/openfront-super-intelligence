@echo off
rem Met le worker en pause : la tache en cours sauvegarde son checkpoint et continue sur une autre machine.
if not exist "%~dp0worker-data" mkdir "%~dp0worker-data"
type nul > "%~dp0worker-data\PAUSE"
echo Worker en pause. Lancer RESUME_WORKER.bat pour reprendre.
timeout /t 3 >nul
