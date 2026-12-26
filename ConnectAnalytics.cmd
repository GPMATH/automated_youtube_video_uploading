@echo off
setlocal
cd /d "%~dp0"
set "ONEBOLT_ANALYTICS_ONLY=1"
echo Connect YouTube Analytics read-only. Keep existing YOUTUBE_OAUTH unchanged.
call ConnectYouTube.cmd %*
exit /b %errorlevel%
