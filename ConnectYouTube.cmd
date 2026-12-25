@echo off
cd /d "%~dp0"
py -3 -m venv "%LOCALAPPDATA%\OneBoltLaterEnv" || goto fail
set "PY=%LOCALAPPDATA%\OneBoltLaterEnv\Scripts\python.exe"
"%PY%" -m pip install "google-auth-oauthlib>=1.2,<2" || goto fail
"%PY%" connect_youtube.py || goto fail
exit /b 0
:fail
echo Setup failed. Check Python 3 and the error above.
pause
exit /b 1
