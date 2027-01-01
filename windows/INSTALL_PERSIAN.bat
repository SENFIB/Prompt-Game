@echo off
setlocal EnableExtensions
title Days Gone - Persian Localization (Install)
set "PAKNAME=zz_Persian_P.pak"
set "SRC=%~dp0%PAKNAME%"
set "LOGF=%~dp0install_log.txt"
echo ==========================================================
echo    Days Gone   -   Persian Localization   -   INSTALL
echo ==========================================================
echo.
echo start %DATE% %TIME% >>"%LOGF%"

if not exist "%SRC%" goto nopak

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

echo Game folder was NOT found automatically.
echo Example: C:\Games\Days Gone
set /p "GAME=Type the game folder path and press Enter: "
if defined GAME set GAME=%GAME:"=%

:havegame
if not defined GAME goto nogame
if "%GAME:~-1%"=="\" set "GAME=%GAME:~0,-1%"
set "PAKDIR=%GAME%\BendGame\Content\Paks"
if not exist "%PAKDIR%" goto baddir
echo Game folder : %GAME%
echo Pak folder  : %PAKDIR%

if not exist "%~dp0_backup" mkdir "%~dp0_backup"
if exist "%PAKDIR%\%PAKNAME%" copy /y "%PAKDIR%\%PAKNAME%" "%~dp0_backup\%PAKNAME%.bak" >nul

copy /y "%SRC%" "%PAKDIR%\%PAKNAME%" >nul
if not exist "%PAKDIR%\%PAKNAME%" goto copyfail

for %%A in ("%SRC%") do set "S1=%%~zA"
for %%A in ("%PAKDIR%\%PAKNAME%") do set "S2=%%~zA"
if not "%S1%"=="%S2%" goto copyfail

echo.
echo [OK] Installed: %PAKDIR%\%PAKNAME%   (%S2% bytes)
echo installed %DATE% %TIME% size=%S2% >>"%LOGF%"
echo.
echo NOW IN THE GAME:
echo    Options - Language - Text - choose ONE:
echo        1) English (Middle East)
echo        2) Arabic
echo        3) Croatian
echo    and turn SUBTITLES on.
echo.
echo Tell me which one shows Persian correctly.
echo.
pause
exit /b 0

:nopak
echo [ERROR] %PAKNAME% is not next to this .bat file.
echo Unzip the package first: right click the zip - Extract All
echo then run INSTALL_PERSIAN.bat from the extracted folder.
echo.
pause
exit /b 1

:nogame
echo [ERROR] No path entered.
pause
exit /b 1

:baddir
echo [ERROR] Not a Days Gone folder: %GAME%
echo It must contain: BendGame\Content\Paks
pause
exit /b 1

:copyfail
echo [ERROR] Copy failed. Close the game and try again, or run as Administrator.
pause
exit /b 1
