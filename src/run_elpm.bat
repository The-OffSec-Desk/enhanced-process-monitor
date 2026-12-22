@echo off
setlocal

set PYTHON_CMD=python
%PYTHON_CMD% -c "import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)" >nul 2>&1
if errorlevel 1 (
    echo Python 3.9 or newer is required.
    exit /b 1
)

set REQUIREMENTS_FILE=requirements.txt
set GUI_MODE=0
for %%A in (%*) do if /I "%%~A"=="--gui" set GUI_MODE=1
if "%GUI_MODE%"=="1" set REQUIREMENTS_FILE=requirements-gui.txt

%PYTHON_CMD% -c "import psutil, textual, anthropic" >nul 2>&1
if errorlevel 1 goto install_requirements
if "%GUI_MODE%"=="1" (
    %PYTHON_CMD% -c "import PyQt6" >nul 2>&1
    if errorlevel 1 goto install_requirements
)
goto run_elpm

:install_requirements
echo Installing ELPM dependencies from %REQUIREMENTS_FILE%...
%PYTHON_CMD% -m pip install -r %REQUIREMENTS_FILE%
if errorlevel 1 exit /b 1

:run_elpm
%PYTHON_CMD% elpm_main.py %*
exit /b %errorlevel%
