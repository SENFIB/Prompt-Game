<#
    DGR_Install_Persian.ps1 - نصب/حذف بسته‌ی فارسی‌سازی Days Gone
    ---------------------------------------------------------------
    نصب:  powershell -ExecutionPolicy Bypass -File .\DGR_Install_Persian.ps1
    حذف:  powershell -ExecutionPolicy Bypass -File .\DGR_Install_Persian.ps1 -Remove
    مسیر بازی به‌صورت خودکار پیدا می‌شود؛ در صورت نیاز: -GameDir 'C:\Games\Days Gone'
#>
[CmdletBinding()]
param(
    [string]$GameDir = '',
    [string]$PakName = 'zz_Persian_P.pak',
    [switch]$Remove
)
$ErrorActionPreference = 'Stop'

function Find-GameDir {
    if ($GameDir -and (Test-Path $GameDir)) { return (Resolve-Path $GameDir).Path }
    foreach ($c in @('C:\Games\Days Gone','C:\Games\DaysGone','D:\Games\Days Gone',
        'C:\Program Files (x86)\Steam\steamapps\common\Days Gone',
        'D:\SteamLibrary\steamapps\common\Days Gone','E:\SteamLibrary\steamapps\common\Days Gone')) {
        if (Test-Path (Join-Path $c 'BendGame\Content\Paks')) { return $c }
    }
    throw "پوشه‌ی بازی پیدا نشد. از پارامتر -GameDir استفاده کنید."
}

$game = Find-GameDir
$pakDir  = Join-Path $game 'BendGame\Content\Paks'
$srcPak  = Join-Path $PSScriptRoot $PakName
$dstPak  = Join-Path $pakDir $PakName
$backup  = Join-Path $PSScriptRoot '_backup'
$log     = Join-Path $PSScriptRoot 'install_log.txt'
New-Item -ItemType Directory -Force -Path $backup | Out-Null
function Log($m) { $line = "$(Get-Date -Format s)  $m"; Write-Host $line; Add-Content -Path $log -Value $line -Encoding UTF8 }

Write-Host ''
Write-Host '=== Days Gone - Persian Localization ===' -ForegroundColor Cyan
Log "game dir: $game"

if ($Remove) {
    if (Test-Path $dstPak) { Remove-Item $dstPak -Force; Log "removed $dstPak" ; Write-Host 'بسته‌ی فارسی حذف شد. بازی دوباره اصلی است.' -ForegroundColor Yellow }
    else { Write-Host 'بسته‌ای برای حذف پیدا نشد.' -ForegroundColor Yellow }
    return
}

if (-not (Test-Path $srcPak)) { throw "فایل $PakName در کنار این اسکریپت پیدا نشد." }

# پشتیبان‌گیری از فایل هم‌نام (اگر وجود داشته باشد)
if (Test-Path $dstPak) {
    $bk = Join-Path $backup ($PakName + '.' + (Get-Date -Format 'yyyyMMdd-HHmmss') + '.bak')
    Copy-Item $dstPak $bk -Force
    Log "backup: $bk"
}

Copy-Item $srcPak $dstPak -Force
$size = (Get-Item $dstPak).Length
Log "installed: $dstPak ($size bytes)"

Write-Host ''
Write-Host 'نصب انجام شد ✅' -ForegroundColor Green
Write-Host 'در بازی به منوی تنظیمات › زبان بروید و زبان «متن» را روی یکی از این‌ها بگذارید:' -ForegroundColor Cyan
Write-Host '   1) English (Middle East)  2) Arabic  3) Croatian' -ForegroundColor White
Write-Host 'زیرنویس دیالوگ‌ها را هم روشن کنید.' -ForegroundColor Cyan
Write-Host ''
Write-Host 'اگر متن فارسی به‌شکل مربع یا جدا نشان داده شد، همان را به من بگویید تا فونت را اصلاح کنم.' -ForegroundColor Yellow
