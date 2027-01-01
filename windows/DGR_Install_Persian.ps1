<#
    DGR_Install_Persian.ps1  -  alternative installer (batch file is recommended)
    Run:  powershell -NoProfile -ExecutionPolicy Bypass -File .\DGR_Install_Persian.ps1
    Remove: add  -Remove
    Optional: -GameDir "C:\Games\Days Gone"
#>
param(
    [string]$GameDir = '',
    [string]$PakName = 'zz_Persian_P.pak',
    [switch]$Remove
)

$ErrorActionPreference = 'Continue'
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch {}

function Pause-End($code) {
    Write-Host ''
    Write-Host 'Press Enter to close...'
    try { $null = Read-Host } catch { Start-Sleep -Seconds 15 }
    exit $code
}

function Find-Game {
    if ($GameDir -and (Test-Path (Join-Path $GameDir 'BendGame\Content\Paks'))) { return (Resolve-Path $GameDir).Path }
    $list = @(
        'C:\Games\Days Gone', 'C:\Games\DaysGone', 'D:\Games\Days Gone', 'F:\Games\Days Gone',
        'C:\Program Files (x86)\Steam\steamapps\common\Days Gone',
        'C:\Program Files\Steam\steamapps\common\Days Gone',
        'D:\SteamLibrary\steamapps\common\Days Gone',
        'E:\SteamLibrary\steamapps\common\Days Gone'
    )
    foreach ($p in $list) { if (Test-Path (Join-Path $p 'BendGame\Content\Paks')) { return $p } }
    return $null
}

try {
    Write-Host '=== Days Gone - Persian Localization ===' -ForegroundColor Cyan
    $game = Find-Game
    if (-not $game) {
        $ans = Read-Host 'Game folder not found. Type the path (example: C:\Games\Days Gone)'
        if ($ans) { $ans = $ans.Trim('"').TrimEnd('\') }
        if ($ans -and (Test-Path (Join-Path $ans 'BendGame\Content\Paks'))) { $game = $ans }
    }
    if (-not $game) { Write-Host '[ERROR] Days Gone folder not found.' -ForegroundColor Red; Pause-End 1 }

    $pakDir = Join-Path $game 'BendGame\Content\Paks'
    $dst    = Join-Path $pakDir $PakName
    $src    = Join-Path $PSScriptRoot $PakName
    Write-Host "Game folder : $game"

    if ($Remove) {
        if (Test-Path $dst) { Remove-Item $dst -Force; Write-Host '[OK] Removed.' -ForegroundColor Green }
        else { Write-Host 'Nothing to remove.' -ForegroundColor Yellow }
        Pause-End 0
    }

    if (-not (Test-Path $src)) {
        Write-Host "[ERROR] $PakName not found next to this script. Unzip the package first." -ForegroundColor Red
        Pause-End 1
    }
    $backup = Join-Path $PSScriptRoot '_backup'
    if (-not (Test-Path $backup)) { New-Item -ItemType Directory -Path $backup | Out-Null }
    if (Test-Path $dst) { Copy-Item $dst (Join-Path $backup ($PakName + '.bak')) -Force }

    Copy-Item $src $dst -Force
    if (-not (Test-Path $dst)) { Write-Host '[ERROR] Copy failed (is the game running?).' -ForegroundColor Red; Pause-End 1 }
    $s1 = (Get-Item $src).Length; $s2 = (Get-Item $dst).Length
    if ($s1 -ne $s2) { Write-Host '[ERROR] File size mismatch after copy.' -ForegroundColor Red; Pause-End 1 }

    Write-Host "[OK] Installed: $dst ($s2 bytes)" -ForegroundColor Green
    Write-Host ''
    Write-Host 'In game: Options - Language - Text -> English (Middle East) / Arabic / Croatian'
    Write-Host 'Turn subtitles ON.'
    Pause-End 0
} catch {
    Write-Host ('[ERROR] ' + $_.Exception.Message) -ForegroundColor Red
    Pause-End 1
}
