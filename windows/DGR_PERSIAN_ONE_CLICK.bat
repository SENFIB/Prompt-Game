@echo off
setlocal
title Days Gone - Persian
cls
echo ========================================================
echo    Days Gone   -   Persian patch   -   ONE CLICK
echo ========================================================
echo.
set "GAME="
if exist "C:\Games\Days Gone\BendGame\Content\Paks" set "GAME=C:\Games\Days Gone"
if not defined GAME if exist "C:\Games\DaysGone\BendGame\Content\Paks" set "GAME=C:\Games\DaysGone"
if not defined GAME if exist "C:\Games\DAYS GONE\BendGame\Content\Paks" set "GAME=C:\Games\DAYS GONE"
if not defined GAME if exist "D:\Games\Days Gone\BendGame\Content\Paks" set "GAME=D:\Games\Days Gone"
if not defined GAME if exist "F:\Games\Days Gone\BendGame\Content\Paks" set "GAME=F:\Games\Days Gone"
if not defined GAME if exist "C:\Program Files (x86)\Steam\steamapps\common\Days Gone\BendGame\Content\Paks" set "GAME=C:\Program Files (x86)\Steam\steamapps\common\Days Gone"
if not defined GAME if exist "C:\Program Files\Steam\steamapps\common\Days Gone\BendGame\Content\Paks" set "GAME=C:\Program Files\Steam\steamapps\common\Days Gone"
if not defined GAME if exist "D:\SteamLibrary\steamapps\common\Days Gone\BendGame\Content\Paks" set "GAME=D:\SteamLibrary\steamapps\common\Days Gone"
if not defined GAME if exist "E:\SteamLibrary\steamapps\common\Days Gone\BendGame\Content\Paks" set "GAME=E:\SteamLibrary\steamapps\common\Days Gone"
if defined GAME goto found
echo Game folder was not found automatically.
set /p "GAME=Type the game folder path and press Enter: "
if defined GAME set GAME=%GAME:"=%
:found
if not defined GAME goto noend
if "%GAME:~-1%"=="\" set "GAME=%GAME:~0,-1%"
set "PAKDIR=%GAME%\BendGame\Content\Paks"
if not exist "%PAKDIR%" goto baddir
echo Game folder : %GAME%

set "URL=https://www.dropbox.com/scl/fi/7jecnjclevzm1ttp8wbui/zz_Persian_P.pak?rlkey=8yxlruix3in3awn0kh1tem57n&dl=1"
set "TMP=%TEMP%\zz_Persian_P.pak"
if exist "%TMP%" del /q "%TMP%" >nul 2>&1
echo.
echo Downloading patch, about 6.4 MB, please wait...
curl.exe -L --fail -o "%TMP%" "%URL%" 2>nul
if exist "%TMP%" goto gotit
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ProgressPreference='SilentlyContinue'; try { Invoke-WebRequest -UseBasicParsing -Uri '%URL%' -OutFile '%TMP%' } catch { }" >nul 2>&1
if exist "%TMP%" goto gotit
goto nodl

:gotit
for %%A in ("%TMP%") do set "SZ=%%~zA"
echo Downloaded: %SZ% bytes
if not "%SZ%"=="6651334" goto badsize

if not exist "%~dp0_backup" mkdir "%~dp0_backup" >nul 2>&1
if exist "%PAKDIR%\zz_Persian_P.pak" copy /y "%PAKDIR%\zz_Persian_P.pak" "%~dp0_backup\zz_Persian_P.pak.bak" >nul
copy /y "%TMP%" "%PAKDIR%\zz_Persian_P.pak" >nul
if not exist "%PAKDIR%\zz_Persian_P.pak" goto copyfail
for %%A in ("%PAKDIR%\zz_Persian_P.pak") do set "SZ2=%%~zA"
if not "%SZ2%"=="6651334" goto copyfail

echo.
echo [OK]  INSTALLED SUCCESSFULLY
echo File: %PAKDIR%\zz_Persian_P.pak  (%SZ2% bytes)
echo.
echo Now start the game and set:
echo    Options  -  Language  -  Text  -  choose ONE of:
echo       English (Middle East)   /   Arabic   /   Croatian
echo.
echo Then tell me which one shows Persian text correctly.
echo.
pause
exit /b 0

:nodl
echo [ERROR] Download failed. Turn off VPN/proxy or antivirus and try again.
goto end2
:badsize
echo [ERROR] Download was incomplete: %SZ% bytes instead of 6651334.
echo Delete %TMP% and run again.
goto end2
:baddir
echo [ERROR] Not a Days Gone folder: %GAME%
echo It must contain BendGame\Content\Paks
goto end2
:copyfail
echo [ERROR] Copy failed. Close the game first. If it still fails, run as Administrator.
goto end2
:noend
echo [ERROR] No path entered.
:end2
echo.
pause
exit /b 1
