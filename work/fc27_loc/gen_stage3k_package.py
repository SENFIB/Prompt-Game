# -*- coding: utf-8 -*-
"""Stage3k: collector script package.
Asks user's PC to (1) find + copy legacy loc DB files (Data\\loc etc.),
(2) verify Stage3g install state, zip everything for Dropbox upload."""
import zipfile, hashlib, os

PS1 = r'''# FC27 Stage3k collector
# Finds legacy language DB files + verifies Stage3g install. ASCII only.
$ErrorActionPreference = "Continue"
Write-Host ""
Write-Host "=============================================="
Write-Host " FC27 Stage3k Collector"
Write-Host " Finds loc DB files + checks FA patch install"
Write-Host "=============================================="
Write-Host ""

$report = New-Object System.Collections.Generic.List[string]
function Log([string]$s){ $script:report.Add($s); Write-Host $s }

# --- 1. Find game folder ---
$candidates = @(
  "C:\Games\EA Sports FC 27",
  "C:\Program Files (x86)\EA Games\EA SPORTS FC 27",
  "C:\Program Files\EA Games\EA SPORTS FC 27",
  "D:\Games\EA Sports FC 27",
  "E:\Games\EA Sports FC 27",
  "C:\Games\FC 27",
  "D:\EA Sports FC 27"
)
$game = $null
foreach ($c in $candidates) { if (Test-Path $c) { $game = $c; break } }
if (-not $game) {
  foreach ($d in (Get-PSDrive -PSProvider FileSystem)) {
    $p = Join-Path $d.Root "Games\EA Sports FC 27"
    if (Test-Path $p) { $game = $p; break }
  }
}
if (-not $game) {
  $game = Read-Host "Game folder not found automatically. Paste game folder path (e.g. C:\Games\EA Sports FC 27)"
  $game = $game.Trim('"')
}
Log "Game folder: $game"

$desktop = [Environment]::GetFolderPath("Desktop")
$outRoot = Join-Path $desktop "FC27_Stage3k_Out"
if (Test-Path $outRoot) { Remove-Item $outRoot -Recurse -Force }
New-Item -ItemType Directory -Path $outRoot | Out-Null
$copyDir = Join-Path $outRoot "loc_files"
New-Item -ItemType Directory -Path $copyDir | Out-Null

Log ""
Log "===== 1) Legacy loc folders ====="
$locDirs = @(
  (Join-Path $game "Data\loc"),
  (Join-Path $game "loc"),
  (Join-Path $game "Data\Win32\loc")
)
$copied = 0; $copiedBytes = 0
foreach ($ld in $locDirs) {
  Log ""
  Log "Folder: $ld"
  if (-not (Test-Path $ld)) { Log "  (not found)"; continue }
  $files = Get-ChildItem $ld -Recurse -File -ErrorAction SilentlyContinue
  Log "  files found: $($files.Count)"
  foreach ($f in $files) {
    $rel = $f.FullName.Substring($ld.Length).TrimStart('\')
    Log ("  FILE  {0}  ({1} bytes)" -f $rel, $f.Length)
  }
  # copy priority files: english/arabic/worstcase DBs and any .db <= 40MB
  foreach ($f in $files) {
    $n = $f.Name.ToLower()
    $want = ($n -match 'eng|english|arab|worst|^ar[_-]|_ar\.') -or ($f.Extension -eq '.db' -and $f.Length -le 40MB)
    if ($want -and $f.Length -le 150MB) {
      $safe = ($f.FullName.Substring($game.Length).TrimStart('\') -replace '[\\/:*?"<>|]','_')
      Copy-Item $f.FullName (Join-Path $copyDir $safe) -Force
      $copied++; $copiedBytes += $f.Length
      Log ("  COPIED -> {0}" -f $safe)
    }
  }
}
Log ""
Log ("Copied {0} files, {1} bytes total." -f $copied, $copiedBytes)

Log ""
Log "===== 2) Any .db files under Data (names only) ====="
$dbFiles = Get-ChildItem (Join-Path $game "Data") -Recurse -File -Filter *.db -ErrorAction SilentlyContinue
if ($dbFiles) { foreach ($f in $dbFiles) { R ("  DB {0} ({1} bytes)" -f $f.FullName, $f.Length) } }
else { Log "  (none found under Data)" }

Log ""
Log "===== 3) Stage3g FA patch check ====="
$enDir = Join-Path $game "Data\Win32\superbundlelayout\installpackage_00\en"
Log "Folder: $enDir"
if (Test-Path $enDir) {
  foreach ($f in (Get-ChildItem $enDir -File)) {
    Log ("  FILE {0}  size={1}  modified={2}" -f $f.Name, $f.Length, $f.LastWriteTime)
  }
  $toc = Join-Path $enDir "en.toc"
  if (Test-Path $toc) {
    $h = (Get-FileHash $toc -Algorithm SHA256).Hash
    Log "  en.toc SHA256: $h"
    Log "  (patched en.toc size = 700, cas_01.cas size = 330323)"
  }
} else { Log "  (folder not found!)" }

Log ""
Log "===== 4) Data top-level folders ====="
$dataDir = Join-Path $game "Data"
if (Test-Path $dataDir) {
  foreach ($d in (Get-ChildItem $dataDir -Directory)) { Log "  DIR $($d.Name)" }
}

$reportPath = Join-Path $outRoot "REPORT.txt"
$report | Out-File -FilePath $reportPath -Encoding utf8
Copy-Item $reportPath (Join-Path $desktop "Stage3k_REPORT.txt") -Force

$zip = Join-Path $desktop "FC27_Stage3k_LocCollect.zip"
if (Test-Path $zip) { Remove-Item $zip -Force }
Compress-Archive -Path (Join-Path $outRoot "*") -DestinationPath $zip -Force

Write-Host ""
Write-Host "=============================================="
Write-Host " DONE!"
Write-Host " Zip created on Desktop: FC27_Stage3k_LocCollect.zip"
Write-Host " Upload this zip to Dropbox: Games/FC 27/03_User_Outputs"
Write-Host " Then tell me: uploaded done"
Write-Host "=============================================="
Write-Host ""
Read-Host "Press Enter to close"
'''

BAT = "@echo off\r\ncd /d \"%~dp0\"\r\npowershell -ExecutionPolicy Bypass -File \"%~dp0COLLECT_LOC_FILES.ps1\"\r\npause\r\n"
README = """FC27 Stage3k Collector
======================
1) Double-click  RUN_COLLECT.bat
2) Wait until it says DONE
3) On Desktop you get:  FC27_Stage3k_LocCollect.zip
4) Upload that zip to Dropbox folder:  Games / FC 27 / 03_User_Outputs
5) Tell me: uploaded done

What it does:
- Finds your game folder automatically (or asks you to paste the path)
- Lists + copies legacy language DB files from Data\\loc (english/arabic .db files)
- Reports all .db files under Data
- Checks the Stage3g FA patch install state (en.toc / cas_01.cas sizes)
- Packs REPORT.txt + copied loc files into one zip
"""

base = os.path.join(os.path.dirname(os.path.abspath(__file__)), "stage3k_package")
os.makedirs(base, exist_ok=True)
def w(name, text):
    p = os.path.join(base, name)
    with open(p, "w", encoding="utf-8-sig", newline="") as f:
        f.write(text.replace("\r\n", "\n").replace("\n", "\r\n"))
    return p
w("COLLECT_LOC_FILES.ps1", PS1)
open(os.path.join(base,"RUN_COLLECT.bat"),"wb").write(BAT.encode("ascii"))
w("README.txt", README)

zip_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "FC27_Stage3k_Collector_Package.zip")
with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
    for n in ("COLLECT_LOC_FILES.ps1", "RUN_COLLECT.bat", "README.txt"):
        z.write(os.path.join(base, n), n)
data = open(zip_path, "rb").read()
print("package:", zip_path, len(data), "bytes sha256:", hashlib.sha256(data).hexdigest())
