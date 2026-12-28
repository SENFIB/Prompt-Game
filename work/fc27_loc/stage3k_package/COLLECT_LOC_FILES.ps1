# FC27 Stage3k collector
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
