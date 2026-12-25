@echo off
setlocal
cd /d "%~dp0" || goto fail
set "ENV_DIR=%LOCALAPPDATA%\OneBoltLaterEnv"
set "ENV_PY=%ENV_DIR%\Scripts\python.exe"
if exist "%ENV_PY%" (
    call :probe "%ENV_PY%"
    if not errorlevel 1 goto install
)
call :probe py -3
if not errorlevel 1 goto create
call :probe python
if not errorlevel 1 goto create
call :probe python3
if not errorlevel 1 goto create
for /d %%P in ("%LOCALAPPDATA%\Programs\Python\Python3*" "%ProgramFiles%\Python3*") do (
    if exist "%%~fP\python.exe" (
        call :probe "%%~fP\python.exe"
        if not errorlevel 1 goto create
    )
)
echo No usable Python 3.10+ with Tk was found.
echo Install Python 3.12 or newer from https://www.python.org/downloads/windows/
echo Include Tcl/Tk and pip, enable Add Python to PATH, then run this file again.
pause
exit /b 1

:probe
%* -c "import sys, tkinter, venv; sys.exit(sys.version_info < (3,10))" >nul 2>&1
if errorlevel 1 exit /b 1
set BOOT=%*
exit /b 0

:create
%BOOT% -m venv "%ENV_DIR%" || goto fail
:install
"%ENV_PY%" -m pip install "google-auth-oauthlib>=1.2,<2" || goto fail
"%ENV_PY%" connect_youtube.py || goto fail
exit /b 0

:fail
echo Setup failed. Check the message above.
pause
exit /b 1
