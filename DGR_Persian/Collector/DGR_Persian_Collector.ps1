#requires -Version 5.1
<#
.SYNOPSIS
  DGR (Days Gone Remastered) Persian localization file collector.

.DESCRIPTION
  Read-only inventory + selective collection of the files the Persian
  localization / dubbing pipeline needs.  It never modifies the game folder.
  It creates one ZIP that you upload to Dropbox /Games/DGR/Upload/ (or, if the
  Dropbox desktop app is installed, it copies the ZIP there automatically).

.EXAMPLE
  powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\DGR_Persian_Collector.ps1

.EXAMPLE
  powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\DGR_Persian_Collector.ps1 -AutoUpload -IncludeAudio

.NOTES
  - Game folder is only read.
  - -IncludeAudio adds .wem/.bnk/.ogg files and can make the ZIP large.
  - -IncludeMainPak adds the big main .pak files; needed only if the localization
    files are not already available as loose files.
#>
[CmdletBinding()]
param(
    [string]$GameRoot = '',
    [string]$OutputDir = 'DGR_Persian_Inventory',
    [switch]$AutoUpload,
    [switch]$IncludeAudio,
    [switch]$IncludeMainPak,
    [int]$MaxFileSizeMB = 512
)

$ErrorActionPreference = 'Stop'
$OutputEncoding = [System.Text.Encoding]::UTF8

function Write-FA([string]$Text) { Write-Host $Text -ForegroundColor Cyan }

# --- locate the game --------------------------------------------------------
$candidates = @(
    $GameRoot,
    $env:DGR_GAME_ROOT,
    'C:\Games\Days Gone',
    'D:\Games\Days Gone',
    'E:\Games\Days Gone',
    'C:\Program Files (x86)\Steam\steamapps\common\Days Gone',
    'D:\SteamLibrary\steamapps\common\Days Gone',
    'C:\Program Files\Epic Games\DaysGone'
) | Where-Object { -not [string]::IsNullOrWhiteSpace($_) } | Select-Object -Unique

$resolved = $null
foreach ($candidate in $candidates) {
    if (Test-Path -LiteralPath $candidate -PathType Container) {
        $resolved = (Resolve-Path -LiteralPath $candidate).Path
        break
    }
}
if (-not $resolved) {
    Write-FA 'پوشهٔ بازی پیدا نشد. مسیر را با -GameRoot مشخص کنید.'
    throw 'Game folder was not found. Pass -GameRoot "C:\Games\Days Gone".'
}
$GameRootFull = $resolved
Write-FA "بازی: $GameRootFull"

$OutputDirFull = [System.IO.Path]::GetFullPath($OutputDir)
if ($OutputDirFull.Equals($GameRootFull, [System.StringComparison]::OrdinalIgnoreCase)) {
    throw 'OutputDir cannot be the game folder.'
}
New-Item -ItemType Directory -Force -Path $OutputDirFull | Out-Null

# --- what to collect --------------------------------------------------------
$patterns = @(
    'BendGame\Content\Paks\Lang\*',
    'BendGame\Content\Localization\**\*',
    'BendGame\Content\Subtitles\**\*',
    'BendGame\Content\btinfo\btinfo.txt',
    'BendGame\Content\sfpakss\sfpakinfo.bin',
    'BendGame\Config\*',
    'Engine\Content\Slate\Fonts\**\*',
    'BendGame\Content\Libraries\UI\Blueprints\Fonts\**\*'
)
if ($IncludeMainPak)    { $patterns += 'BendGame\Content\Paks\*.pak' }
if ($IncludeAudio)      { $patterns += 'BendGame\Content\**\*.wem'; $patterns += 'BendGame\Content\**\*.bnk'; $patterns += 'BendGame\Content\**\*.ogg' }

$files = @()
foreach ($pattern in $patterns) {
    $resolved_pattern = Join-Path $GameRootFull $pattern
    $files += Get-Item -Path $resolved_pattern -ErrorAction SilentlyContinue
}
$files = @($files | Where-Object { -not $_.PSIsContainer } | Sort-Object FullName -Unique)

$maxBytes = [int64]$MaxFileSizeMB * 1MB
$collected = 0
$skipped = 0
$missing = 0
foreach ($file in $files) {
    if ($file.FullName.StartsWith($OutputDirFull, [System.StringComparison]::OrdinalIgnoreCase)) { continue }
    if ($file.Length -gt $maxBytes) { $skipped++; continue }
    $relative = $file.FullName.Substring($GameRootFull.Length).TrimStart('\', '/')
    $destination = Join-Path $OutputDirFull $relative
    $destinationDir = Split-Path -Parent $destination
    New-Item -ItemType Directory -Force -Path $destinationDir | Out-Null
    Copy-Item -LiteralPath $file.FullName -Destination $destination -Force
    $collected++
}

# --- manifest ---------------------------------------------------------------
$manifest = @(
    foreach ($file in $files) {
        [pscustomobject]@{
            RelativePath = $file.FullName.Substring($GameRootFull.Length).TrimStart('\', '/')
            SizeBytes    = $file.Length
            LastWriteUtc = $file.LastWriteTimeUtc.ToString('o')
        }
    }
)
$manifest | Export-Csv -LiteralPath (Join-Path $OutputDirFull 'DGR_Persian_Manifest.csv') -NoTypeInformation -Encoding UTF8

# --- zip --------------------------------------------------------------------
$zipPath = Join-Path (Split-Path -Parent $OutputDirFull) 'DGR_Persian_Upload.zip'
if (Test-Path -LiteralPath $zipPath) { Remove-Item -LiteralPath $zipPath -Force }
Compress-Archive -Path (Join-Path $OutputDirFull '*') -DestinationPath $zipPath -Force

# --- optional auto-upload to the Dropbox desktop folder ---------------------
$dropboxRoots = @(
    (Join-Path $env:USERPROFILE 'Dropbox'),
    (Join-Path $env:USERPROFILE 'Dropbox (Personal)'),
    'C:\Dropbox'
) | Where-Object { Test-Path -LiteralPath $_ -PathType Container } | Select-Object -Unique

$uploaded = $false
if ($AutoUpload -and $dropboxRoots) {
    foreach ($root in $dropboxRoots) {
        $targetDir = Join-Path $root 'Games\DGR\Upload'
        New-Item -ItemType Directory -Force -Path $targetDir | Out-Null
        Copy-Item -LiteralPath $zipPath -Destination (Join-Path $targetDir (Split-Path -Leaf $zipPath)) -Force
        $uploaded = $true
        Write-FA "به Dropbox کپی شد: $targetDir"
    }
}

$summary = @(
    'DGR Persian localization collector',
    "Game root: $GameRootFull",
    "Files found: $($files.Count)",
    "Collected: $collected",
    "Skipped (oversize): $skipped",
    "ZIP: $zipPath",
    "Auto-uploaded: $uploaded",
    '',
    'Upload the ZIP to Dropbox /Games/DGR/Upload/ and tell the assistant it is ready.'
) -join [Environment]::NewLine
$summary | Set-Content -LiteralPath (Join-Path $OutputDirFull 'DGR_Persian_Summary.txt') -Encoding UTF8
Write-FA $summary

if (-not $AutoUpload) {
    Write-FA 'اگر اجرا را به‌صورت خودکار می‌خواهید، همراه با -AutoUpload اجرا کنید.'
}
