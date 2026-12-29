@echo off
setlocal
cd /d "%~dp0"
if not exist scp-launcher.exe (
  echo Missing scp-launcher.exe. Re-extract the Launcher + Client archive.
  exit /b 1
)
start "" "%~dp0scp-launcher.exe"
