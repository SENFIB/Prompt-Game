@echo off
title FC27 Persian UI - Install/Backup
rem ============================================================
rem  EA SPORTS FC 27 - Persian localization for en00 database
rem  Replaces en.toc (size fields) + cas_01.cas (raw blocks)
rem  with fully backed-up originals. Reversible.
rem ============================================================
powershell -NoProfile -ExecutionPolicy Bypass -Command "$d='%~dp0'; & (Join-Path $d 'INSTALL_FA.ps1') -Action Install"
echo.
pause
