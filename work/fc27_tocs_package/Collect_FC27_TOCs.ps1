# ============================================================
#  Collect_FC27_TOCs.ps1
#  EA SPORTS FC 27 - همه فایل های .toc پوشه Data\Win32 را پیدا
#  می کند، ZIP می سازد و در Dropbox آپلود می کند.
#  اجرا: روی RUN_COLLECT_TOCS.bat دابل کلیک کن
# ============================================================

param([string]$GamePath = "")

$ErrorActionPreference = "Stop"

function Write-Step($msg) { Write-Host "`n==> $msg" -ForegroundColor Cyan }
function Write-Ok($msg)   { Write-Host "[OK] $msg" -ForegroundColor Green }
function Write-Warn2($msg){ Write-Host "[!] $msg" -ForegroundColor Yellow }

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

    # مسیرهای نصب Steam (کتابخانه های دیگر)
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

    # اسکن پوشه های رایج مثل C:\Games
    foreach ($root in @("C:\Games", "$env:ProgramFiles\EA Games", "${env:ProgramFiles(x86)}\EA Games")) {
        if (Test-Path $root) {
            Get-ChildItem $root -Directory -ErrorAction SilentlyContinue | ForEach-Object {
                $candidates += $_.FullName
            }
        }
    }

    # رجیستری (EA App و بقیه نصب کننده ها)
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
    # مسیر پوشه سینک Dropbox روی همین کامپیوتر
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

# ---------------- شروع ----------------
Write-Host "===============================================" -ForegroundColor Magenta
Write-Host "  FC27 TOC Collector" -ForegroundColor Magenta
Write-Host "===============================================" -ForegroundColor Magenta

Write-Step "گشتن دنبال پوشه بازی..."
$game = Find-GamePath $GamePath

if (-not $game) {
    Write-Warn2 "پوشه بازی اتوماتیک پیدا نشد."
    $game = Read-Host "مسیر پوشه بازی (همان که FC27.exe آنجاست) را Paste کن و Enter بزن"
    $game = $game.Trim().Trim('"')
}

# اگر کاربر مسیر فایل exe یا پوشه Data داده باشد، درستش می کنیم
if (Test-Path $game -PathType Leaf) { $game = Split-Path $game -Parent }
$leaf = Split-Path $game -Leaf
if ($leaf -eq "Win32") {
    $game = Split-Path (Split-Path $game -Parent) -Parent
} elseif ($leaf -eq "Data" -and (Test-Path (Join-Path $game "Win32"))) {
    $game = Split-Path $game -Parent
}

$win32 = Join-Path $game "Data\Win32"
if (-not (Test-Path $win32)) {
    Write-Warn2 "پوشه Data\Win32 پیدا نشد:"
    Write-Host "   $win32"
    Write-Host "مسیر بازی اینه که دادی: $game"
    Read-Host "`nEnter بزن تا بسته شود"
    exit 1
}
Write-Ok "پوشه بازی: $game"

Write-Step "جمع کردن همه فایل های toc..."
$tocs = @(Get-ChildItem -Path $win32 -Recurse -Filter *.toc -File)
if ($tocs.Count -eq 0) {
    Write-Warn2 "هیچ فایل tocی پیدا نشد!"
    Read-Host "`nEnter بزن تا بسته شود"
    exit 1
}
$totalMB = [math]::Round(($tocs | Measure-Object Length -Sum).Sum / 1MB, 2)
Write-Ok "$($tocs.Count) فایل toc پیدا شد (حجم کل: $totalMB MB)"

Write-Step "ساختن ZIP..."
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
Write-Ok "ZIP ساخته شد: $zipPath ($zipMB MB)"

# ---------------- آپلود ----------------
$uploaded = $false

$dbx = Find-DropboxFolder
if ($dbx) {
    Write-Step "پوشه Dropbox پیدا شد؛ ZIP را آنجا می گذارم تا خودش آپلود شود..."
    $targetDir = Join-Path $dbx "Games\FC 27"
    if (-not (Test-Path $targetDir)) {
        New-Item -ItemType Directory -Path $targetDir -Force | Out-Null
    }
    Copy-Item $zipPath (Join-Path $targetDir "FC27_All_TOCs.zip") -Force
    Write-Ok "گذاشته شد اینجا:"
    Write-Host "   $targetDir\FC27_All_TOCs.zip"
    Write-Host "Dropbox خودش آپلودش می کند. چند ثانیه صبر کن تا سینک تمام شود."
    $uploaded = $true
}

if (-not $uploaded) {
    Write-Step "آپلود مستقیم با توکن Dropbox (اختیاری - می توانی رد شوی)"
    Write-Host "اگر می خواهی: توکن را اینطوری بگیر:"
    Write-Host "  1) برو dropbox.com/developers/apps و Create app بزن"
    Write-Host "     (Scoped access + Full Dropbox)"
    Write-Host "  2) تب Permissions: تیک files.metadata.write و files.content.write"
    Write-Host "  3) تب Settings: دکمه Generate کنار Generated access token"
    Write-Host "نمی خواهی؟ فقط Enter بزن و ZIP روی Desktop را دستی بکش توی Dropbox."
    try {
        $secure = Read-Host "توکن را Paste کن (یا Enter برای رد شدن)" -AsSecureString
        $bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
        $token = [Runtime.InteropServices.Marshal]::PtrToStringAuto($bstr)
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr)
    } catch { $token = "" }

    if ($token) {
        try {
            $arg = '{"path":"/Games/FC 27/FC27_All_TOCs.zip","mode":"overwrite","autorename":false,"mute":false}'
            $headers = @{
                "Authorization"    = "Bearer $token"
                "Dropbox-API-Arg"  = $arg
            }
            $bytes = [IO.File]::ReadAllBytes($zipPath)
            $resp = Invoke-RestMethod -Uri "https://content.dropboxapi.com/2/files/upload" `
                -Method Post -Headers $headers `
                -ContentType "application/octet-stream" -Body $bytes
            Write-Ok "آپلود شد! $($resp.name) ($($resp.size) bytes)"
            $uploaded = $true
        } catch {
            Write-Warn2 "آپلود مستقیم نشد: $($_.Exception.Message)"
            Write-Warn2 "ZIP روی Desktop است؛ دستی بکشش توی Dropbox."
        }
    }
}

Write-Host "`n===============================================" -ForegroundColor Magenta
if ($uploaded) {
    Write-Host "  تمام شد! حالا توی چت بگو: رسید" -ForegroundColor Green
} else {
    Write-Host "  ZIP روی Desktop آماده است: $zipPath" -ForegroundColor Yellow
    Write-Host "  آن را بکش توی پوشه Games/FC 27 در Dropbox،" -ForegroundColor Yellow
    Write-Host "  بعد توی چت بگو: رسید" -ForegroundColor Yellow
}
Write-Host "===============================================" -ForegroundColor Magenta
Read-Host "`nEnter بزن تا پنجره بسته شود"
