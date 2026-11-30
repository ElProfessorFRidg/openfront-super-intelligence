@echo off
rem Lanceur du demarrage automatique : AUCUNE fenetre (pythonw.exe, sans console), journal dans worker-data\service.log.
rem Utilise par la tache planifiee "OpenFrontSI-Worker" (autostart.ps1). Ne pas lancer a la main : preferer START_WORKER.bat.
cd /d "%~dp0"
set "TSX_TSCONFIG_PATH=tsconfig.json"
if not exist "%~dp0worker-data" mkdir "%~dp0worker-data"
if exist "%~dp0python\pythonw.exe" (set PYCMD="%~dp0python\pythonw.exe") else if exist "%~dp0python\python.exe" (set PYCMD="%~dp0python\python.exe") else (set PYCMD=pyw -3)
:loop
%PYCMD% -B -m distributed.worker.worker --config worker.json >> "%~dp0worker-data\service.log" 2>&1
if %errorlevel%==3 exit /b 0
if %errorlevel%==2 exit /b 2
if exist "%~dp0worker-data\STOPPED" (del "%~dp0worker-data\STOPPED" & exit /b 0)
ping -n 31 127.0.0.1 >nul
goto loop
