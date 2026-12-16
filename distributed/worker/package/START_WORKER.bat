@echo off
rem Worker OpenFront SI (Windows). Premier lancement : demande l adresse du VPS et le jeton. Redemarre tout seul apres une erreur.
setlocal
cd /d "%~dp0"
set "TSX_TSCONFIG_PATH=tsconfig.json"
if exist "%~dp0python\python.exe" (set PYCMD="%~dp0python\python.exe") else (set PYCMD=py -3)
if exist worker.json goto run
if defined OFSI_NONINTERACTIVE (echo worker.json absent : lancez d abord START_WORKER.bat a la main. & exit /b 1)
%PYCMD% -X utf8 -B -m distributed.worker.worker --config worker.json --init
if not exist worker.json (echo Configuration absente. & pause & exit /b 1)
:run
%PYCMD% -X utf8 -B -m distributed.worker.worker --config worker.json
set RC=%errorlevel%
if %RC%==3 goto already
if %RC%==2 goto fatal
if exist worker-data\STOPPED (del worker-data\STOPPED & exit /b 0)
echo Le worker s est arrete. Redemarrage dans 30 s ^(fermer la fenetre pour arreter^)...
ping -n 31 127.0.0.1 >nul
goto run
:already
if not defined OFSI_NONINTERACTIVE (echo Un worker tourne deja avec ce dossier ^(demarrage automatique^). LOGS_WORKER.bat : journal en direct. STATUS_WORKER.bat : etat. STOP_WORKER.bat : arret. & pause)
exit /b 0
:fatal
echo Arret definitif : voir le message ci-dessus.
if not defined OFSI_NONINTERACTIVE pause
exit /b 2
