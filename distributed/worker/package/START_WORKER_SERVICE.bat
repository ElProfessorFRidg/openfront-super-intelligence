@echo off
rem Lanceur du demarrage automatique (sans fenetre, sans question) : journal dans worker-data\service.log
set OFSI_NONINTERACTIVE=1
if not exist "%~dp0worker-data" mkdir "%~dp0worker-data"
call "%~dp0START_WORKER.bat" >> "%~dp0worker-data\service.log" 2>&1
