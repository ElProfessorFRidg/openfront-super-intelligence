@echo off
setlocal DisableDelayedExpansion
rem Visualiseur en direct OpenFront SI (127.0.0.1 uniquement). Chemins relatifs ; Python portable du ZIP si present (dossier python\), sinon python/py du PATH.
pushd "%~dp0..\.."
if exist "python\python.exe" (set "PY=python\python.exe") else (set "PY=python")
"%PY%" -X utf8 -B -m ofsi.viewer.server %*
set "result=%errorlevel%"
popd
if not defined OFSI_NONINTERACTIVE pause
exit /b %result%
