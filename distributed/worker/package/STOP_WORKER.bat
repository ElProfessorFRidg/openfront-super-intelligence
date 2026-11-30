@echo off
rem Arret propre du worker (lance a la main OU en arriere-plan). La tache en cours sauvegarde son checkpoint et sera reprise ailleurs.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0control.ps1" -Action stop
pause
