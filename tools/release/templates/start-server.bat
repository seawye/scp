@echo off
setlocal
cd /d "%~dp0"
if not exist hybrid.exe (
  echo Missing hybrid.exe. Re-extract the complete archive into a new folder.
  exit /b 1
)
rem EULA consent is interactive; this script never accepts it for the operator.
hybrid.exe %*
set "RESULT=%ERRORLEVEL%"
if not "%RESULT%"=="0" pause
exit /b %RESULT%
