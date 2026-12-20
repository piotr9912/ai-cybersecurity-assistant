@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" (
  py -3 -m venv .venv || goto failed
)
if not exist .venv\ready18 (
  "%PY%" -m pip install -r requirements.txt || goto failed
  echo ok > .venv\ready18
)
"%PY%" -m watchline || goto failed
exit /b 0
:failed
echo Sprawdz komunikat powyzej oraz START_PL.md
pause
exit /b 1
