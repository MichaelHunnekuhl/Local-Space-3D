@echo off
setlocal EnableExtensions EnableDelayedExpansion
chcp 65001 >nul

cd /d "%~dp0"

echo ============================================================================
echo  Local Space 3D Simulation - Virtual Python Environment Setup
echo  Lokale Stellare Umgebung 3D - Einrichtung der virtuellen Python-Umgebung
echo.
echo  Required / Erforderlich: Python 3.10 or newer / oder neuer (64-bit)
echo ============================================================================
echo.

set "PY_CMD="
set "PY_ARGS="

REM 0) Optional explicit python.exe path passed as first argument
if not "%~1"=="" (
    if exist "%~1" (
        "%~1" -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1
        if !errorlevel!==0 (
            set "PY_CMD=%~1"
            set "PY_ARGS="
            goto :python_found
        ) else (
            echo [ERROR / FEHLER] Specified Python is older than 3.10 or invalid: "%~1"
            echo                  Die angegebene Python-Version ist aelter als 3.10 oder ungueltig.
            pause
            exit /b 1
        )
    ) else (
        echo [ERROR / FEHLER] Specified Python executable not found: "%~1"
        echo                  Angegebene Python-Datei nicht gefunden: "%~1"
        pause
        exit /b 1
    )
)

REM 1) Check Windows Python Launcher (py) for Python 3.10+
where py >nul 2>&1
if %errorlevel%==0 (
    py -3 -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1
    if !errorlevel!==0 (
        set "PY_CMD=py"
        set "PY_ARGS=-3"
        goto :python_found
    )
    for %%V in (3.16 3.15 3.14 3.13 3.12 3.11 3.10) do (
        py -%%V -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1
        if !errorlevel!==0 (
            set "PY_CMD=py"
            set "PY_ARGS=-%%V"
            goto :python_found
        )
    )
)

REM 2) Check python on PATH (ignoring WindowsApps stub)
for /f "delims=" %%P in ('where python 2^>nul') do (
    echo "%%P" | findstr /i "WindowsApps" >nul
    if errorlevel 1 (
        "%%P" -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1
        if !errorlevel!==0 (
            set "PY_CMD=%%P"
            set "PY_ARGS="
            goto :python_found
        )
    )
)

REM 3) Check standard Windows Python installation folders (3.10+)
for %%V in (316 315 314 313 312 311 310) do (
    for %%D in ("%LOCALAPPDATA%\Programs\Python\Python%%V" "%ProgramFiles%\Python%%V" "C:\Python%%V") do (
        if exist "%%~D\python.exe" (
            "%%~D\python.exe" -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1
            if !errorlevel!==0 (
                set "PY_CMD=%%~D\python.exe"
                set "PY_ARGS="
                goto :python_found
            )
        )
    )
)

echo [ERROR / FEHLER] No compatible Python installation (3.10+) found!
echo                  Keine kompatible Python-Installation (3.10+) gefunden!
echo.
echo  EN: Please install 64-bit Python 3.10+ from https://www.python.org/downloads/windows/
echo  DE: Bitte installieren Sie 64-Bit-Python 3.10+ von https://www.python.org/downloads/windows/
echo.
pause
exit /b 1

:python_found
echo [OK] Python installation found / Python-Installation gefunden:
if defined PY_ARGS (
    "%PY_CMD%" %PY_ARGS% -c "import sys, platform; print('     Path / Pfad: ', sys.executable); print('     Version:     ', sys.version.split()[0], '(' + platform.architecture()[0] + ')')"
) else (
    "%PY_CMD%" -c "import sys, platform; print('     Path / Pfad: ', sys.executable); print('     Version:     ', sys.version.split()[0], '(' + platform.architecture()[0] + ')')"
)
echo.

if exist "%~dp0hidapi.dll" (
    echo [OK] hidapi.dll found for 3Dconnexion SpaceMouse.
    echo      hidapi.dll fuer 3Dconnexion SpaceMouse im Arbeitsordner gefunden.
) else (
    echo [NOTE / HINWEIS] hidapi.dll not found in application folder.
    echo                  Standard mouse works normally; place hidapi.dll here for 3D mouse support.
    echo                  hidapi.dll wurde nicht gefunden. Standardmaus funktioniert weiterhin;
    echo                  fuer die 3D-Maus legen Sie hidapi.dll im Programmordner ab.
)
echo.

if not exist "%~dp0.venv\Scripts\python.exe" (
    echo [1/4] Creating virtual environment in "%~dp0.venv" ...
    echo       Erstelle virtuelle Umgebung in "%~dp0.venv" ...
    if defined PY_ARGS (
        "%PY_CMD%" %PY_ARGS% -m venv "%~dp0.venv"
    ) else (
        "%PY_CMD%" -m venv "%~dp0.venv"
    )
    if errorlevel 1 (
        echo [ERROR / FEHLER] Failed to create virtual environment.
        echo                  Virtuelle Umgebung konnte nicht erstellt werden.
        pause
        exit /b 1
    )
) else (
    echo [1/4] Virtual environment ".venv" already exists - updating packages.
    echo       Virtuelle Umgebung ".venv" existiert bereits - Pakete werden aktualisiert.
)

set "VENV_PY=%~dp0.venv\Scripts\python.exe"

echo.
echo [2/4] Upgrading pip / Aktualisiere pip ...
"%VENV_PY%" -m pip install --upgrade pip

echo.
echo [3/4] Installing required packages from requirements.txt ...
echo       Installiere benoetigte Pakete aus requirements.txt ...
"%VENV_PY%" -m pip install -r "%~dp0requirements.txt"
if errorlevel 1 (
    echo.
    echo [ERROR / FEHLER] Installation of Python packages failed.
    echo                  Installation der Python-Pakete fehlgeschlagen.
    echo  EN: See README_EN.txt if pip failed with CERTIFICATE_VERIFY_FAILED or long path errors.
    echo  DE: Siehe README_GER.txt bei CERTIFICATE_VERIFY_FAILED oder zu langem Ordnerpfad.
    pause
    exit /b 1
)

echo.
echo [4/4] Verifying installed dependencies (pip check) / Pruefe Abhaengigkeiten ...
"%VENV_PY%" -m pip check

echo.
echo ============================================================================
echo  Installation complete! / Einrichtung erfolgreich abgeschlossen!
echo  EN: Start the program now with:   start_local_space.bat
echo  DE: Starten Sie das Programm mit: start_local_space.bat
echo ============================================================================
echo.
pause
exit /b 0
