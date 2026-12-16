@echo off
del "%~dp0worker-data\PAUSE" 2>nul
echo Worker relance : il reprendra une tache sous peu.
timeout /t 3 >nul
