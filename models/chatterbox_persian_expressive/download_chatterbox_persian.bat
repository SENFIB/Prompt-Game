@echo off
chcp 65001 >nul
title دانلود مدل Chatterbox فارسی — بدون نیاز به پایتون
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0download_chatterbox_persian.ps1" %*
pause
