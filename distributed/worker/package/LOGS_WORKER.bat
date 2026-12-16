@echo off
rem Journal en direct du worker lance en arriere-plan (fermer la fenetre : le worker continue).
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0control.ps1" -Action logs
pause
