@echo off
title FC27 Persian UI - Uninstall (Restore)
powershell -NoProfile -ExecutionPolicy Bypass -Command "$d='%~dp0'; & (Join-Path $d 'INSTALL_FA.ps1') -Action Uninstall"
echo.
pause
