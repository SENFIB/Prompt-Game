@echo off
setlocal
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0Extract_FC27_Stage3c_LocDB_en.ps1" %*
set EXITCODE=%ERRORLEVEL%
echo.
if "%EXITCODE%"=="0" (
  echo SUCCESS. Upload FC27_Stage3c_Output\FC27_Stage3c_LocDB_en.zip
) else (
  echo FAILED with code %EXITCODE%. See FC27_Stage3c_Output\extraction_report.txt
)
pause
exit /b %EXITCODE%
