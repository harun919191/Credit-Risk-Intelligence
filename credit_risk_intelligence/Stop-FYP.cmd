@echo off
setlocal
title Credit Risk Intelligence - Stop
"%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe" -B "%~dp0launcher.py" stop
set "FYP_RESULT=%ERRORLEVEL%"
if not "%FYP_RESULT%"=="0" if not "%FYP_LAUNCHER_NO_PAUSE%"=="1" pause
exit /b %FYP_RESULT%
