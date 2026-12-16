@echo off
rem Etat du worker (en cours / arrete), du demarrage automatique, et fin du journal.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0control.ps1" -Action status
pause
