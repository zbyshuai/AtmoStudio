@echo off
chcp 65001 >nul
setlocal EnableExtensions
set PYTHONUTF8=1
set PYTHONDONTWRITEBYTECODE=1
cd /d "%~dp0"
set "PYTHONPATH=%~dp0src;%PYTHONPATH%"

set "PY_CMD="
call :find_python
if defined PY_CMD goto :run_app

echo [AtmoStudio] Python 3.8+ (with tkinter) was not found on this machine.
echo [AtmoStudio] Attempting automatic Python 3.12 installation...
echo.

where winget >nul 2>&1
if not errorlevel 1 (
    echo [AtmoStudio] Installing Python 3.12 via winget...
    winget install -e --id Python.Python.3.12 --scope user --accept-package-agreements --accept-source-agreements
    call :find_python
    if defined PY_CMD goto :run_app
)

echo [AtmoStudio] Falling back to official Python 3.12 installer download...
if not exist "%~dp0runtime\cache" mkdir "%~dp0runtime\cache"
set "PY_INSTALLER=%~dp0runtime\cache\python-3.12.8-amd64.exe"
powershell -NoProfile -ExecutionPolicy Bypass -Command "try { [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12; Invoke-WebRequest -Uri 'https://www.python.org/ftp/python/3.12.8/python-3.12.8-amd64.exe' -OutFile '%PY_INSTALLER%' -UseBasicParsing; exit 0 } catch { Write-Host $_.Exception.Message; exit 1 }"
if errorlevel 1 (
    echo.
    echo [Error] Failed to download Python installer automatically.
    echo Please install Python 3.12 manually from https://www.python.org/downloads/
    echo Make sure to check "Add python.exe to PATH" during installation.
    pause
    exit /b 1
)

echo [AtmoStudio] Running Python 3.12 installer (passive mode)...
"%PY_INSTALLER%" /passive InstallAllUsers=0 PrependPath=1 Include_pip=1 Include_tcltk=1 Include_test=0
if errorlevel 1 (
    echo.
    echo [Error] Python installation failed or was cancelled.
    pause
    exit /b 1
)

call :find_python
if not defined PY_CMD (
    echo.
    echo [Notice] Python was installed, but PATH has not refreshed yet.
    echo Please close this window and double-click run.bat again.
    pause
    exit /b 0
)

:run_app
%PY_CMD% -m atmostudio.check_deps
if errorlevel 1 (
    echo.
    echo [Error] Dependency check/installation failed.
    pause
    exit /b 1
)

set "PYW_EXE="
for /f "delims=" %%I in ('%PY_CMD% -c "import os, sys; p = os.path.join(os.path.dirname(sys.executable), 'pythonw.exe'); print(p if os.path.isfile(p) else '')"') do set "PYW_EXE=%%I"

if defined PYW_EXE (
    start "" "%PYW_EXE%" -m atmostudio.main
    exit /b 0
)

%PY_CMD% -m atmostudio.main
if errorlevel 1 (
    echo.
    echo [Error] AtmoStudio exited with an error.
    pause
    exit /b 1
)
exit /b 0

:find_python
python -c "import sys, tkinter; raise SystemExit(0 if sys.version_info >= (3, 8) else 1)" >nul 2>&1
if not errorlevel 1 (
    set "PY_CMD=python"
    exit /b 0
)

py -3 -c "import sys, tkinter; raise SystemExit(0 if sys.version_info >= (3, 8) else 1)" >nul 2>&1
if not errorlevel 1 (
    set "PY_CMD=py -3"
    exit /b 0
)

for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python3*" "%ProgramFiles%\Python3*") do (
    if exist "%%~D\python.exe" (
        "%%~D\python.exe" -c "import sys, tkinter; raise SystemExit(0 if sys.version_info >= (3, 8) else 1)" >nul 2>&1
        if not errorlevel 1 (
            set PY_CMD="%%~D\python.exe"
            exit /b 0
        )
    )
)
exit /b 1
