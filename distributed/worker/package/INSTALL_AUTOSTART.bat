@echo off
rem Lance le worker a chaque ouverture de session Windows (sans droits administrateur). Pour annuler : supprimer le raccourci du dossier Demarrage.
set "S=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\OpenFrontSI-Worker.bat"
(echo @echo off& echo start "OpenFront SI worker" /min "%~dp0START_WORKER.bat") > "%S%"
echo Demarrage automatique installe : %S%
pause
