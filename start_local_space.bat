@echo off
setlocal EnableExtensions
chcp 65001 >nul

cd /d "%~dp0"

set "VENV_PY=%~dp0.venv\Scripts\python.exe"

if not exist "%VENV_PY%" (
    echo ============================================================================
    echo  [ERROR]  Virtual environment ".venv" has not been set up yet!
    echo           Please run "setup_venv.bat" first.
    echo.
    echo  [FEHLER] Die virtuelle Umgebung ".venv" wurde noch nicht eingerichtet!
    echo           Bitte fuehren Sie zuerst "setup_venv.bat" aus.
    echo ============================================================================
    echo.
    pause
    exit /b 1
)

"%VENV_PY%" -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1
if errorlevel 1 (
    echo [ERROR]  The virtual environment uses a Python version older than 3.10.
    echo          Please delete ".venv" and run "setup_venv.bat" with Python 3.10+.
    echo [FEHLER] Die virtuelle Umgebung nutzt eine Python-Version aelter als 3.10.
    echo          Bitte loeschen Sie ".venv" und fuehren Sie "setup_venv.bat" mit Python 3.10+ aus.
    pause
    exit /b 1
)

REM Prepend application folder to PATH so hidapi.dll is always discovered
set "PATH=%~dp0;%~dp0.venv\Scripts;%PATH%"

echo Starting Local Space 3D Simulation...
echo Starte Lokale Stellare Umgebung 3D-Simulation...
"%VENV_PY%" "%~dp0main.py"
set "EXIT_CODE=%errorlevel%"

if not "%EXIT_CODE%"=="0" (
    echo.
    echo ============================================================================
    echo  EN: The program exited with error code %EXIT_CODE%.
    echo  DE: Das Programm wurde mit Fehlercode %EXIT_CODE% beendet.
    echo ============================================================================
    pause
)

exit /b %EXIT_CODE%
