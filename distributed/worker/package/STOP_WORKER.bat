@echo off
rem Arret propre : la tache en cours sauvegarde son checkpoint et sera reprise ailleurs.
if not exist "%~dp0worker-data" mkdir "%~dp0worker-data"
type nul > "%~dp0worker-data\STOP"
type nul > "%~dp0worker-data\STOPPED"
echo Arret demande.
timeout /t 3 >nul
