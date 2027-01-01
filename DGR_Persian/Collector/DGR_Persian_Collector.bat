@echo off
setlocal
rem One-click launcher for the Persian localization collector.
rem It only reads the game folder and writes a ZIP next to this folder.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0DGR_Persian_Collector.ps1" -OutputDir "%~dp0DGR_Persian_Inventory" %*
if errorlevel 1 (
    echo.
    echo The collector failed. Send the messages above to the assistant.
) else (
    echo.
    echo Done. If Dropbox did not sync automatically, upload DGR_Persian_Upload.zip
    echo to Dropbox /Games/DGR/Upload/ and tell the assistant.
    if exist "%~dp0DGR_Persian_Inventory" start "" "%~dp0DGR_Persian_Inventory"
)
pause
