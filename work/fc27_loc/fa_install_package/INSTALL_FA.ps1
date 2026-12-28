
#Requires -Version 5.1
<#
.SYNOPSIS
  Installs the FC27 Persian en00 UI text (en.toc size fields + cas_01.cas
  rewrite with RAW blocks). Fully backed up and reversible.
.NOTES
  - Finds the game Data folder (layout.toc + Win32) via: -DataRoot / FC27_DATA_ROOT
    / script ancestors / Steam libraryfolders.vdf / bounded drive scan / manual paste.
  - BACKUP: copies en.toc + cas_01.cas to a timestamped folder NEXT TO THIS SCRIPT
    (FC27_FA_Backup_yyyyMMdd_HHmmss) before touching anything. Aborts if backup fails.
  - CAS: only chunk 2268921989 region (offsets 0..21804) is rewritten; appendix files
    untouched (size delta +308,519 bytes appended shift is handled). Wait: file grows;
    Frostbite reads chunks by TOC offsets only, so growth is safe.
  - TOC: only the two size words (G1, G2) are patched; offsets unchanged.
  - Uninstall restores both files byte-for-byte from the backup.
#>
param(
    [string]$DataRoot = '',
    [ValidateSet('Install','Uninstall')][string]$Action = 'Install'
)
$ErrorActionPreference = 'Stop'
$script:ScriptDir = $PSScriptRoot

function Write-Step($m){ Write-Host "==> $m" -ForegroundColor Cyan }
function Write-Ok($m){ Write-Host "[OK] $m" -ForegroundColor Green }
function Write-FailLine($m){ Write-Host "[FAIL] $m" -ForegroundColor Red }

function Test-DataRoot([string]$p){
    if (-not $p) { return $false }
    $p = $p.Trim().Trim('"')
    if (-not (Test-Path -LiteralPath $p)) { return $false }
    return (Test-Path -LiteralPath (Join-Path $p 'layout.toc')) -and (Test-Path -LiteralPath (Join-Path $p 'Win32'))
}

function Find-DataRoot {
    if (Test-DataRoot $DataRoot) { return (Resolve-Path -LiteralPath $DataRoot).Path }
    if ($env:FC27_DATA_ROOT -and (Test-DataRoot $env:FC27_DATA_ROOT)) { return (Resolve-Path -LiteralPath $env:FC27_DATA_ROOT).Path }
    $cur = $script:ScriptDir
    for ($i=0; $i -lt 8 -and $cur; $i++){
        if (Test-DataRoot $cur) { return (Resolve-Path -LiteralPath $cur).Path }
        $parent = Split-Path -Parent $cur
        if ($parent -eq $cur) { break }
        $cur = $parent
    }
    # Steam libraries
    $steamRoots = @()
    foreach ($reg in @('HKLM:\SOFTWARE\WOW6432Node\Valve\Steam','HKLM:\SOFTWARE\Valve\Steam','HKCU:\Software\Valve\Steam')){
        try { $v=(Get-ItemProperty -Path $reg -ErrorAction Stop).InstallPath; if($v){ $steamRoots += $v } } catch {}
    }
    foreach ($sr in $steamRoots){
        $vdf = Join-Path $sr 'steamapps\libraryfolders.vdf'
        if (Test-Path -LiteralPath $vdf){
            $libs = @($sr)
            foreach ($line in (Get-Content -LiteralPath $vdf)){
                if ($line -match '"path"\s+"([^"]+)"') { $libs += $Matches[1].Replace('\','/') }
            }
            foreach ($lib in $libs){
                $cand = Join-Path $lib 'steamapps\common\EA SPORTS FC 27\Data'
                if (Test-DataRoot $cand) { return (Resolve-Path -LiteralPath $cand).Path }
            }
        }
    }
    # Bounded scan of Games / EA Games on fixed drives
    foreach ($drive in [System.IO.DriveInfo]::GetDrives()){
        if ($drive.DriveType -ne 'Fixed') { continue }
        foreach ($sub in @('Games','EA Games')){
            $base = Join-Path $drive.RootDirectory.FullName $sub
            if (-not (Test-Path -LiteralPath $base)) { continue }
            foreach ($cand in (Get-ChildItem -LiteralPath $base -Directory -ErrorAction SilentlyContinue | Select-Object -ExpandProperty FullName)){
                if (Test-DataRoot $cand) { return $cand }
                $inner = Join-Path $cand 'Data'
                if (Test-DataRoot $inner) { return $inner }
            }
        }
    }
    # Manual prompt (falls back to nothing)
    Write-Host ''
    Write-Host 'Game folder not found automatically.' -ForegroundColor Yellow
    Write-Host 'Paste the Data folder path (folder containing layout.toc and Win32), then press Enter:'
    $inp = Read-Host 'DataRoot'
    if ($inp -and (Test-DataRoot $inp)) { return (Resolve-Path -LiteralPath $inp.Trim().Trim('"')).Path }
    throw "DataRoot not found. Pass -DataRoot <path to Data folder>."
}

function New-Backup([string]$dataRoot){
    $ts = Get-Date -Format 'yyyyMMdd_HHmmss'
    $bk = Join-Path $script:ScriptDir ("FC27_FA_Backup_" + $ts)
    New-Item -ItemType Directory -Path $bk -Force | Out-Null
    $tocP = Join-Path $dataRoot 'superbundlelayout\installpackage_00\en\loc\en.toc'
    $casP = Join-Path $dataRoot 'superbundlelayout\installpackage_00\en\cas_01.cas'
    Copy-Item -LiteralPath $tocP -Destination (Join-Path $bk 'en.toc.orig') -Force
    Copy-Item -LiteralPath $casP -Destination (Join-Path $bk 'cas_01.cas.orig') -Force
    $a = (Get-FileHash -LiteralPath $tocP -Algorithm SHA256).Hash
    $b = (Get-FileHash -LiteralPath (Join-Path $bk 'en.toc.orig') -Algorithm SHA256).Hash
    if ($a -ne $b) { throw 'Backup verification failed for en.toc' }
    $a = (Get-FileHash -LiteralPath $casP -Algorithm SHA256).Hash
    $b = (Get-FileHash -LiteralPath (Join-Path $bk 'cas_01.cas.orig') -Algorithm SHA256).Hash
    if ($a -ne $b) { throw 'Backup verification failed for cas_01.cas' }
    Write-Ok "Backup saved: $bk"
    return $bk
}

function Find-LatestBackup {
    $dirs = Get-ChildItem -LiteralPath $script:ScriptDir -Directory -Filter 'FC27_FA_Backup_*' -ErrorAction SilentlyContinue | Sort-Object Name -Descending
    if ($dirs) { return $dirs[0].FullName }
    return $null
}

Write-Step "FC27 Persian UI - $Action"
$dataRoot = Find-DataRoot
Write-Host "DataRoot: $dataRoot"
$tocPath = Join-Path $dataRoot 'superbundlelayout\installpackage_00\en\loc\en.toc'
$casPath = Join-Path $dataRoot 'superbundlelayout\installpackage_00\en\cas_01.cas'
foreach ($p in @($tocPath,$casPath)){ if (-not (Test-Path -LiteralPath $p)) { throw "Missing: $p" } }
$newToc = Join-Path $script:ScriptDir 'en.toc'
$newCas = Join-Path $script:ScriptDir 'cas_01.cas'
foreach ($p in @($newToc,$newCas)){ if (-not (Test-Path -LiteralPath $p)) { throw "Package file missing: $p" } }

if ($Action -eq 'Install'){
    $bk = New-Backup $dataRoot
    Set-Content -LiteralPath (Join-Path $script:ScriptDir 'FC27_FA_LAST_BACKUP.txt') -Value $bk -Encoding UTF8
    Write-Step 'Installing Persian en.toc + cas_01.cas ...'
    Copy-Item -LiteralPath $newToc -Destination $tocPath -Force
    try {
        Copy-Item -LiteralPath $newCas -Destination $casPath -Force
    } catch {
        Write-FailLine "cas_01.cas copy failed: $_"
        Write-Step 'Restoring originals from backup...'
        Copy-Item -LiteralPath (Join-Path $bk 'en.toc.orig') -Destination $tocPath -Force
        throw
    }
    Write-Ok 'Installed. Launch the game - English menus should now show Persian.'
    Write-Ok "Backup: $bk"
    Write-Host 'To uninstall: run UNINSTALL_FA.bat (restores byte-for-byte).'
} else {
    $bk = Find-LatestBackup
    if (-not $bk) { throw 'No backup folder found next to this script. Restore manually from your own copy.' }
    Write-Step "Restoring from: $bk"
    Copy-Item -LiteralPath (Join-Path $bk 'en.toc.orig') -Destination $tocPath -Force
    Copy-Item -LiteralPath (Join-Path $bk 'cas_01.cas.orig') -Destination $casPath -Force
    Write-Ok 'Restored original files. Game is back to default English.'
}
