# ============================================================
#  FC27 TOC Collector
#  1) Finds the game folder
#  2) Copies ALL *.toc files from Data\Win32
#  3) Makes FC27_All_TOCs.zip on Desktop
#  4) Uploads it (Dropbox folder if installed, else you upload)
#  Run: double-click RUN_COLLECT_TOCS.bat
# ============================================================

param([string]$GamePath = "")

$ErrorActionPreference = "Stop"

function Find-GamePath {
    param([string]$Hint)
    if ($Hint) { return $Hint }

    $candidates = @(
        "C:\Games\EA Sports FC 27",
        "$env:ProgramFiles\EA Games\EA SPORTS FC 27",
        "${env:ProgramFiles(x86)}\EA Games\EA SPORTS FC 27",
        "$env:ProgramFiles\EA SPORTS FC 27",
        "${env:ProgramFiles(x86)}\Steam\steamapps\common\EA SPORTS FC 27",
        "$env:ProgramFiles\Steam\steamapps\common\EA SPORTS FC 27"
    )

    # scan common roots like C:\Games
    foreach ($root in @("C:\Games", "$env:ProgramFiles\EA Games", "${env:ProgramFiles(x86)}\EA Games")) {
        if (Test-Path $root) {
            Get-ChildItem $root -Directory -ErrorAction SilentlyContinue | ForEach-Object {
                $candidates += $_.FullName
            }
        }
    }

    # other Steam libraries
    try {
        $vdfPaths = @(
            "$env:ProgramFiles\Steam\steamapps\libraryfolders.vdf",
            "${env:ProgramFiles(x86)}\Steam\steamapps\libraryfolders.vdf"
        )
        foreach ($vdf in $vdfPaths) {
            if (Test-Path $vdf) {
                $content = Get-Content $vdf -Raw
                foreach ($m in [regex]::Matches($content, '"path"\s+"([^"]+)"')) {
                    $lib = $m.Groups[1].Value.Replace('\\', '\')
                    $candidates += Join-Path $lib "steamapps\common\EA SPORTS FC 27"
                }
            }
        }
    } catch {}

    # registry (EA App etc.)
    try {
        $unKeys = @(
            "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*",
            "HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*"
        )
        foreach ($k in $unKeys) {
            Get-ItemProperty $k -ErrorAction SilentlyContinue |
                Where-Object { $_.DisplayName -match "FC 27" } |
                ForEach-Object {
                    if ($_.InstallLocation) { $candidates += $_.InstallLocation.Trim().Trim('"') }
                }
        }
    } catch {}

    foreach ($c in $candidates) {
        if ($c -and (Test-Path (Join-Path $c "Data\Win32"))) { return $c }
    }
    return $null
}

function Find-DropboxFolder {
    $info = Join-Path $env:LOCALAPPDATA "Dropbox\info.json"
    if (Test-Path $info) {
        try {
            $j = Get-Content $info -Raw | ConvertFrom-Json
            foreach ($prop in $j.PSObject.Properties) {
                if ($prop.Value.path) { return $prop.Value.path }
            }
        } catch {}
    }
    $c = Join-Path $env:USERPROFILE "Dropbox"
    if (Test-Path $c) { return $c }
    return $null
}

# ---------------- start ----------------
Write-Host "========================================"
Write-Host " FC27 TOC Collector"
Write-Host "========================================"

Write-Host "`nStep 1/4: Finding game folder..."
$game = Find-GamePath $GamePath

if (-not $game) {
    Write-Host "Game folder NOT found automatically."
    $game = Read-Host "Paste your game folder path, then press Enter"
    $game = $game.Trim().Trim('"')
}

# fix if user pasted the .exe file or Data / Win32 folder
if (Test-Path $game -PathType Leaf) { $game = Split-Path $game -Parent }
$leaf = Split-Path $game -Leaf
if ($leaf -eq "Win32") {
    $game = Split-Path (Split-Path $game -Parent) -Parent
} elseif ($leaf -eq "Data" -and (Test-Path (Join-Path $game "Win32"))) {
    $game = Split-Path $game -Parent
}

$win32 = Join-Path $game "Data\Win32"
if (-not (Test-Path $win32)) {
    Write-Host "ERROR: Data\Win32 not found in:"
    Write-Host "  $win32"
    Read-Host "`nPress Enter to close"
    exit 1
}
Write-Host "OK Game folder: $game"

Write-Host "`nStep 2/4: Collecting .toc files..."
$tocs = @(Get-ChildItem -Path $win32 -Recurse -Filter *.toc -File)
if ($tocs.Count -eq 0) {
    Write-Host "ERROR: No .toc files found!"
    Read-Host "`nPress Enter to close"
    exit 1
}
$totalMB = [math]::Round(($tocs | Measure-Object Length -Sum).Sum / 1MB, 2)
Write-Host "OK Found $($tocs.Count) .toc files ($totalMB MB)"

Write-Host "`nStep 3/4: Making ZIP..."
$desktop = [Environment]::GetFolderPath('Desktop')
$zipPath = Join-Path $desktop "FC27_All_TOCs.zip"
if (Test-Path $zipPath) { Remove-Item $zipPath -Force }

$stage = Join-Path $env:TEMP "FC27_All_TOCs_staging"
if (Test-Path $stage) { Remove-Item $stage -Recurse -Force }
New-Item -ItemType Directory -Path $stage -Force | Out-Null

foreach ($f in $tocs) {
    $rel = $f.FullName.Substring($win32.Length).TrimStart('\')
    $dest = Join-Path $stage $rel
    $destDir = Split-Path $dest -Parent
    if (-not (Test-Path $destDir)) {
        New-Item -ItemType Directory -Path $destDir -Force | Out-Null
    }
    Copy-Item $f.FullName $dest -Force
}

Compress-Archive -Path (Join-Path $stage "*") -DestinationPath $zipPath -CompressionLevel Optimal
$zipMB = [math]::Round((Get-Item $zipPath).Length / 1MB, 2)
Write-Host "OK ZIP ready: $zipPath ($zipMB MB)"

Write-Host "`nStep 4/4: Upload"
$uploaded = $false

$dbx = Find-DropboxFolder
if ($dbx) {
    $targetDir = Join-Path $dbx "Games\FC 27"
    if (-not (Test-Path $targetDir)) {
        New-Item -ItemType Directory -Path $targetDir -Force | Out-Null
    }
    Copy-Item $zipPath (Join-Path $targetDir "FC27_All_TOCs.zip") -Force
    Write-Host "OK Copied to your Dropbox folder:"
    Write-Host "  $targetDir\FC27_All_TOCs.zip"
    Write-Host "Dropbox will upload it by itself in a few seconds."
    $uploaded = $true
}

if (-not $uploaded) {
    Write-Host "Your ZIP is on the Desktop: FC27_All_TOCs.zip"
    Write-Host "Easiest way: open dropbox.com -> Games/FC 27 -> Upload -> pick that file."
    Write-Host ""
    Write-Host "OR upload from here with a Dropbox token:"
    Write-Host "  1) dropbox.com/developers/apps -> Create app (Scoped + Full Dropbox)"
    Write-Host "  2) Permissions tab: tick files.content.write"
    Write-Host "  3) Settings tab: Generate token, copy it"
    $ans = Read-Host "Type TOKEN and press Enter, OR just press Enter to finish now"
    if ($ans -eq "TOKEN") {
        try {
            $secure = Read-Host "Paste token" -AsSecureString
            $bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
            $token = [Runtime.InteropServices.Marshal]::PtrToStringAuto($bstr)
            [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr)
        } catch { $token = "" }

        if ($token) {
            try {
                $arg = '{"path":"/Games/FC 27/FC27_All_TOCs.zip","mode":"overwrite","autorename":false,"mute":false}'
                $headers = @{
                    "Authorization"   = "Bearer $token"
                    "Dropbox-API-Arg" = $arg
                }
                $bytes = [IO.File]::ReadAllBytes($zipPath)
                $resp = Invoke-RestMethod -Uri "https://content.dropboxapi.com/2/files/upload" `
                    -Method Post -Headers $headers `
                    -ContentType "application/octet-stream" -Body $bytes
                Write-Host "OK Uploaded: $($resp.name)"
                $uploaded = $true
            } catch {
                Write-Host "Upload failed: $($_.Exception.Message)"
                Write-Host "Use the manual way (Desktop ZIP -> dropbox.com)."
            }
        }
    }
}

Write-Host "`n========================================"
if ($uploaded) {
    Write-Host " DONE! Go back to chat and say: done"
} else {
    Write-Host " DONE (manual upload)."
    Write-Host " ZIP on Desktop -> dropbox.com -> Games/FC 27 -> Upload"
    Write-Host " Then go back to chat and say: done"
}
Write-Host "========================================"
Read-Host "`nPress Enter to close"
