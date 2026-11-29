@echo off
rem Worker OpenFront SI (Windows). Premier lancement : demande l adresse du VPS et le jeton. Redemarre automatiquement apres une erreur.
setlocal
cd /d "%~dp0"
if exist "%~dp0python\python.exe" (set PYCMD="%~dp0python\python.exe") else (set PYCMD=py -3)
if not exist worker.json %PYCMD% -X utf8 -B -m distributed.worker.worker --config worker.json --init
if not exist worker.json (echo Configuration absente. & pause & exit /b 1)
:loop
%PYCMD% -X utf8 -B -m distributed.worker.worker --config worker.json
if %errorlevel%==2 (echo Arret definitif : voir le message ci-dessus. & pause & exit /b 2)
if exist worker-data\STOPPED (del worker-data\STOPPED & exit /b 0)
echo Le worker s est arrete. Redemarrage dans 30 s (fermer la fenetre pour arreter)...
timeout /t 30 /nobreak >nul
goto loop
