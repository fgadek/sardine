@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    py -m venv .venv
    if errorlevel 1 goto :error
)
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto :error
echo.
echo SARD.INE - instalacja zakonczona.
pause
exit /b 0
:error
echo.
echo Instalacja nieudana. Odczytaj komunikat powyzej.
pause
exit /b 1
