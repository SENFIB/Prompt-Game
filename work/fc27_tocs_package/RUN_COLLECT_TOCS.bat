@echo off
chcp 65001 >nul
title FC27 TOC Collector
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0Collect_FC27_TOCs.ps1"
pause
