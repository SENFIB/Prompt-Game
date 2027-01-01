@echo off
setlocal EnableExtensions
title Days Gone - Persian Localization (Remove)
set "PAKNAME=zz_Persian_P.pak"
echo ==========================================================
echo    Days Gone   -   remove Persian localization
echo ==========================================================
echo.
set "GAME="
if exist "C:\Games\Days Gone\BendGame\Content\Paks" set "GAME=C:\Games\Days Gone"
if not defined GAME if exist "C:\Games\DaysGone\BendGame\Content\Paks" set "GAME=C:\Games\DaysGone"
if not defined GAME if exist "D:\Games\Days Gone\BendGame\Content\Paks" set "GAME=D:\Games\Days Gone"
if not defined GAME if exist "F:\Games\Days Gone\BendGame\Content\Paks" set "GAME=F:\Games\Days Gone"
if not defined GAME if exist "C:\Program Files (x86)\Steam\steamapps\common\Days Gone\BendGame\Content\Paks" set "GAME=C:\Program Files (x86)\Steam\steamapps\common\Days Gone"
if not defined GAME if exist "C:\Program Files\Steam\steamapps\common\Days Gone\BendGame\Content\Paks" set "GAME=C:\Program Files\Steam\steamapps\common\Days Gone"
if not defined GAME if exist "D:\SteamLibrary\steamapps\common\Days Gone\BendGame\Content\Paks" set "GAME=D:\SteamLibrary\steamapps\common\Days Gone"
if not defined GAME if exist "E:\SteamLibrary\steamapps\common\Days Gone\BendGame\Content\Paks" set "GAME=E:\SteamLibrary\steamapps\common\Days Gone"
if not defined GAME if exist "C:\Games\DAYS GONE\BendGame\Content\Paks" set "GAME=C:\Games\DAYS GONE"
if defined GAME goto havegame
set /p "GAME=Type the game folder path and press Enter: "
if defined GAME set GAME=%GAME:"=%
:havegame
if not defined GAME goto cancelled
if "%GAME:~-1%"=="\" set "GAME=%GAME:~0,-1%"
set "PAKDIR=%GAME%\BendGame\Content\Paks"
if not exist "%PAKDIR%\%PAKNAME%" goto notfound
del /q "%PAKDIR%\%PAKNAME%"
echo [OK] Removed. The game is back to its original state.
echo.
pause
exit /b 0
:notfound
echo Nothing to remove in: %PAKDIR%
echo.
pause
exit /b 0
:cancelled
echo Cancelled.
pause
exit /b 1
