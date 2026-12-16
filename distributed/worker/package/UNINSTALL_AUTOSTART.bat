@echo off
rem Supprime le demarrage automatique du worker (tache planifiee et raccourci de demarrage).
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0autostart.ps1" -Remove
pause
