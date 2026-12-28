@echo off
cd /d "%~dp0"
powershell -ExecutionPolicy Bypass -File "%~dp0COLLECT_LOC_FILES.ps1"
pause
