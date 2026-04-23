@echo off
setlocal EnableExtensions

REM Create a virtual environment, install dependencies, then start the backend.
set "ROOT_DIR=%~dp0"
set "BACKEND_DIR=%ROOT_DIR%backend"
set "VENV_DIR=%ROOT_DIR%.venv"
set "REQUIREMENTS=%BACKEND_DIR%\requirements.txt"
set "VENV_PY=%VENV_DIR%\Scripts\python.exe"

cd /d "%ROOT_DIR%"
if errorlevel 1 goto :pause_and_exit

set "PY_CMD="
if not defined PY_CMD (
	py -3.10 -c "import sys" >nul 2>nul
	if not errorlevel 1 set "PY_CMD=py -3.10"
)
if not defined PY_CMD (
	py -3.9 -c "import sys" >nul 2>nul
	if not errorlevel 1 set "PY_CMD=py -3.9"
)
if not defined PY_CMD (
	py -3.8 -c "import sys" >nul 2>nul
	if not errorlevel 1 set "PY_CMD=py -3.8"
)
if not defined PY_CMD (
	python -c "import sys" >nul 2>nul
	if not errorlevel 1 set "PY_CMD=python"
)

if not defined PY_CMD (
	echo Python 3.8-3.10 was not found.
	echo Install Python 3.8-3.10 and make sure py or python is available in PATH.
	goto :pause_and_exit
)

%PY_CMD% -c "import sys; raise SystemExit(0 if (3,8) <= sys.version_info[:2] <= (3,10) else 1)" >nul 2>nul
if errorlevel 1 (
	echo Python 3.8-3.10 is required.
	goto :pause_and_exit
)

if not exist "%VENV_PY%" (
	echo Creating virtual environment...
	%PY_CMD% -m venv "%VENV_DIR%"
	if errorlevel 1 goto :venv_failed
)

"%VENV_PY%" -c "import sys; raise SystemExit(0 if (3,8) <= sys.version_info[:2] <= (3,10) else 1)" >nul 2>nul
if errorlevel 1 (
	echo Existing virtual environment uses an unsupported Python version.
	echo Remove the .venv folder and run this script again.
	goto :pause_and_exit
)

echo Upgrading pip and installing dependencies...
"%VENV_PY%" -m pip install --upgrade pip setuptools wheel
if errorlevel 1 goto :pip_failed

"%VENV_PY%" -m pip install -r "%REQUIREMENTS%"
if errorlevel 1 goto :deps_failed

cd /d "%BACKEND_DIR%"
if errorlevel 1 goto :backend_failed

"%VENV_PY%" app.py
if errorlevel 1 goto :app_failed

goto :pause_and_exit

:venv_failed
echo Failed to create the virtual environment.
goto :pause_and_exit

:pip_failed
echo Failed to upgrade pip, setuptools, or wheel.
goto :pause_and_exit

:deps_failed
echo Failed to install dependencies from backend\requirements.txt.
goto :pause_and_exit

:backend_failed
echo Failed to enter the backend directory.
goto :pause_and_exit

:app_failed
echo Backend exited with an error.
goto :pause_and_exit

:pause_and_exit
pause
endlocal