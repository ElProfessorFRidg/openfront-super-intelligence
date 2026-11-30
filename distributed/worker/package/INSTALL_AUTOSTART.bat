@echo off
rem Demarrage automatique du worker au demarrage de Windows, pour TOUS les utilisateurs (droits administrateur).
cd /d "%~dp0"
net session >nul 2>&1
if %errorlevel%==0 goto admin
echo Pour demarrer le worker au demarrage de Windows pour TOUS les utilisateurs, il faut les droits administrateur.
choice /c ON /m "Relancer en administrateur (O) ou installer seulement pour mon compte (N)"
if errorlevel 2 goto useronly
powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
exit /b
:admin
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0autostart.ps1"
goto end
:useronly
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0autostart.ps1" -UserOnly
:end
pause
