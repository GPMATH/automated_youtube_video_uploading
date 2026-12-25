@echo off
setlocal DisableDelayedExpansion
cd /d "%~dp0" || goto fail
set "OAUTH_FILE=%~1"
set "SELECTED="
set "ENV_PY="
echo Looking for a working Python 3.8 or later. Tk is optional.
if defined ONEBOLT_PYTHON (
  set "CANDIDATE=%ONEBOLT_PYTHON%"
  call :probe
)
if not defined SELECTED if exist "%LOCALAPPDATA%\OneBoltLaterEnv\Scripts\python.exe" (
  set "CANDIDATE=%LOCALAPPDATA%\OneBoltLaterEnv\Scripts\python.exe"
  call :probe
)
for %%N in (python.exe python3.exe) do (
  for /f "delims=" %%P in ('where.exe %%N 2^>nul') do (
    set "CANDIDATE=%%P"
    call :probe
  )
)
if not defined SELECTED (
  for /f "delims=" %%P in ('py -3 -c "import sys;print(sys.executable)" 2^>nul') do (
    set "CANDIDATE=%%P"
    call :probe
  )
)
if not defined SELECTED (
  for /d %%P in ("%LOCALAPPDATA%\Programs\Python\Python3*" "%LOCALAPPDATA%\Python\pythoncore-3*" "%ProgramFiles%\Python3*" "%SystemDrive%\Python3*" "%USERPROFILE%\miniconda3*" "%USERPROFILE%\anaconda3*") do (
    set "CANDIDATE=%%~fP\python.exe"
    call :probe
  )
)
if defined SELECTED goto install
echo No compatible interpreter found automatically.
echo Paste the full path of a trusted python.exe or press Enter to exit.
set "CANDIDATE="
set /p "CANDIDATE=Python path: "
if not defined CANDIDATE exit /b 1
set "CANDIDATE=%CANDIDATE:"=%"
call :probe
if not defined SELECTED goto fail

:install
echo Using "%ENV_PY%"
"%ENV_PY%" -m pip install "google-auth-oauthlib>=1.2,<2" || goto fail
"%ENV_PY%" connect_youtube.py "%OAUTH_FILE%" || goto fail
exit /b 0

:probe
if defined SELECTED exit /b 0
if not exist "%CANDIDATE%" exit /b 1
echo Checking "%CANDIDATE%"
"%CANDIDATE%" -I -c "import sys; print('Python',sys.version.split()[0],sys.executable); sys.exit(sys.version_info[:2] < (3,8) or sys.version_info.major != 3)"
if errorlevel 1 exit /b 1
set "TAG="
for /f "delims=" %%V in ('""%CANDIDATE%" -I -c "import sys;print(sys.implementation.cache_tag)""') do set "TAG=%%V"
if not defined TAG exit /b 1
set "ENV_DIR=%LOCALAPPDATA%\OneBoltLater\%TAG%"
set "ENV_PY=%ENV_DIR%\Scripts\python.exe"
if /i "%CANDIDATE%"=="%LOCALAPPDATA%\OneBoltLaterEnv\Scripts\python.exe" (
  set "ENV_PY=%CANDIDATE%"
  goto checkpip
)
if exist "%ENV_PY%" (
  "%ENV_PY%" -m pip --version >nul 2>&1
  if not errorlevel 1 goto checkpip
)
"%CANDIDATE%" -I -m venv "%ENV_DIR%" || exit /b 1
:checkpip
"%ENV_PY%" -m pip --version || exit /b 1
set "SELECTED=yes"
exit /b 0

:fail
echo Setup failed. Check the version and message above.
pause
exit /b 1
