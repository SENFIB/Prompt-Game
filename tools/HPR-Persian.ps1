[CmdletBinding()]
param(
    [string]$GameRoot = "",
    [string]$Mode = "fa_fa_dub",
    [string]$Manifest = "",
    [switch]$Apply,
    [switch]$Uninstall,
    [switch]$Detailed
)

# No Python, .NET SDK, or third-party module is required.  This script uses
# only Windows PowerShell/.NET cmdlets and the CSV files beside this script.
$ErrorActionPreference = "Stop"
$script:ModeIds = @("en_en", "fa_en", "en_fa_dub", "fa_fa_dub")
$script:ModeSettings = @{
    en_en     = @{ Text = "en"; Audio = "en" }
    fa_en     = @{ Text = "fa"; Audio = "en" }
    en_fa_dub = @{ Text = "en"; Audio = "fa_dub" }
    fa_fa_dub = @{ Text = "fa"; Audio = "fa_dub" }
}
$script:ReceiptRelative = "NFSMods_Persian/powershell_receipt"
$script:BackupRelative = "NFSMods_Persian/backup/powershell"

function Normalize-Relative([string]$Value) {
    if ([string]::IsNullOrWhiteSpace($Value)) { throw "A relative path is empty" }
    $value = $Value.Replace([string][char]92, "/")
    # Manifest paths are relative to the package/game root.  Remove accidental
    # leading separators before Path.Combine can treat them as rooted paths.
    $value = $value.TrimStart([char]47)
    $parts = $value.Split([char]47)
    if ([string]::IsNullOrWhiteSpace($value) -or $value.Contains(":") -or ($parts -contains "") -or ($parts -contains ".") -or ($parts -contains "..")) {
        throw "Unsafe relative path: $Value"
    }
    return $value
}

function Normalize-Hash([string]$Value, [switch]$AllowNull) {
    if ([string]::IsNullOrWhiteSpace($Value) -or $Value -eq "-") {
        if ($AllowNull) { return $null }
        throw "A SHA-256 value is missing"
    }
    if ($Value -notmatch "^[0-9a-fA-F]{64}$") { throw "Invalid SHA-256: $Value" }
    return $Value.ToLowerInvariant()
}

function Get-SafeFullPath([string]$Base, [string]$Relative) {
    $Relative = Normalize-Relative $Relative
    $baseFull = [IO.Path]::GetFullPath($Base)
    $native = $Relative.Replace("/", [string][IO.Path]::DirectorySeparatorChar)
    $native = $native.TrimStart([IO.Path]::DirectorySeparatorChar)
    if ([IO.Path]::IsPathRooted($native)) { throw "Rooted path is not allowed: $Relative" }
    $full = [IO.Path]::GetFullPath([IO.Path]::Combine($baseFull, $native))
    $prefix = $baseFull
    $separator = [string][IO.Path]::DirectorySeparatorChar
    if (-not ($prefix.EndsWith($separator))) { $prefix += $separator }
    # Compare with the same separator style on both sides.
    $fullForCompare = $full.Replace([string][char]92, "/")
    $prefixForCompare = $prefix.Replace([string][char]92, "/")
    if (-not ($fullForCompare.StartsWith($prefixForCompare, [StringComparison]::OrdinalIgnoreCase))) {
        throw "Path escapes its allowed root: Base=$baseFull; Relative=$Relative; Full=$full"
    }
    return $full
}

function Assert-Inside([string]$Path, [string]$Root) {
    $rootFull = [IO.Path]::GetFullPath($Root)
    $separator = [string][IO.Path]::DirectorySeparatorChar
    if (-not ($rootFull.EndsWith($separator))) { $rootFull += $separator }
    $pathForCompare = $Path.Replace([string][char]92, "/")
    $rootForCompare = $rootFull.Replace([string][char]92, "/")
    if (-not ($pathForCompare.StartsWith($rootForCompare, [StringComparison]::OrdinalIgnoreCase))) {
        throw "Path is outside the backup root: Path=$Path; Root=$rootFull"
    }
}

function Assert-NotReparse([string]$Path) {
    $item = Get-Item -LiteralPath $Path -Force -ErrorAction SilentlyContinue
    if ($null -ne $item -and (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0)) {
        throw "Reparse points/symlinks are not allowed: $Path"
    }
}

function Get-Sha256([string]$Path) {
    $sha = [Security.Cryptography.SHA256]::Create()
    $stream = $null
    try {
        $stream = [IO.File]::OpenRead($Path)
        $hash = $sha.ComputeHash($stream)
        return ([BitConverter]::ToString($hash)).Replace("-", "").ToLowerInvariant()
    } finally {
        if ($null -ne $stream) { $stream.Dispose() }
        $sha.Dispose()
    }
}

function Copy-Atomic([string]$Source, [string]$Destination) {
    $parent = [IO.Path]::GetDirectoryName($Destination)
    if (-not ([IO.Directory]::Exists($parent))) { [IO.Directory]::CreateDirectory($parent) | Out-Null }
    $temp = $Destination + "." + [Guid]::NewGuid().ToString("N") + ".tmp"
    try {
        [IO.File]::Copy($Source, $temp, $false)
        if ([IO.File]::Exists($Destination)) {
            [IO.File]::Replace($temp, $Destination, $null)
        } else {
            [IO.File]::Move($temp, $Destination)
        }
    } finally {
        if ([IO.File]::Exists($temp)) { [IO.File]::Delete($temp) }
    }
}

function Write-TextAtomic([string]$Path, [string]$Content) {
    $parent = [IO.Path]::GetDirectoryName($Path)
    if (-not ([IO.Directory]::Exists($parent))) { [IO.Directory]::CreateDirectory($parent) | Out-Null }
    $temp = $Path + "." + [Guid]::NewGuid().ToString("N") + ".tmp"
    try {
        [IO.File]::WriteAllText($temp, $Content)
        if ([IO.File]::Exists($Path)) {
            [IO.File]::Replace($temp, $Path, $null)
        } else {
            [IO.File]::Move($temp, $Path)
        }
    } finally {
        if ([IO.File]::Exists($temp)) { [IO.File]::Delete($temp) }
    }
}

function Write-CsvAtomic([string]$Path, [array]$Rows) {
    $parent = [IO.Path]::GetDirectoryName($Path)
    if (-not ([IO.Directory]::Exists($parent))) { [IO.Directory]::CreateDirectory($parent) | Out-Null }
    $temp = $Path + "." + [Guid]::NewGuid().ToString("N") + ".tmp"
    try {
        $Rows | Export-Csv -LiteralPath $temp -NoTypeInformation -Encoding UTF8
        if ([IO.File]::Exists($Path)) {
            [IO.File]::Replace($temp, $Path, $null)
        } else {
            [IO.File]::Move($temp, $Path)
        }
    } finally {
        if ([IO.File]::Exists($temp)) { [IO.File]::Delete($temp) }
    }
}

function Nullable-Text([string]$Value) {
    if ($null -eq $Value -or [string]::IsNullOrWhiteSpace($Value)) { return "-" }
    return $Value
}

function Read-Receipt([string]$CsvPath, [string]$InfoPath) {
    $meta = @{}
    foreach ($line in @(Get-Content -LiteralPath $InfoPath)) {
        if ($line -match "^([^=]+)=(.*)$") { $meta[$Matches[1]] = $Matches[2] }
    }
    if ($meta["kind"] -ne "hpr-language-modes-powershell") { throw "Invalid PowerShell receipt kind" }
    $rows = @(Import-Csv -LiteralPath $CsvPath)
    return [pscustomobject]@{ Meta = $meta; Rows = $rows }
}

try {
    if ([string]::IsNullOrWhiteSpace($GameRoot)) { $GameRoot = Read-Host "Enter the HPR game folder" }
    $GameRoot = [IO.Path]::GetFullPath($GameRoot)
    if (-not ([IO.Directory]::Exists($GameRoot))) { throw "Game root is not a directory: $GameRoot" }
    if ([string]::IsNullOrWhiteSpace($Manifest)) { $Manifest = Join-Path $PSScriptRoot "modes.csv" }
    $manifestPath = [IO.Path]::GetFullPath($Manifest)
    $packageRoot = [IO.Path]::GetDirectoryName($manifestPath)
    $infoPath = Join-Path $PSScriptRoot "package.info"
    if (-not ([IO.File]::Exists($infoPath))) { throw "package.info is missing" }
    if (-not ([IO.File]::Exists($manifestPath))) { throw "modes.csv is missing: $manifestPath" }

    $gameExe = Join-Path $GameRoot "NFS11Remastered.exe"
    if (-not ([IO.File]::Exists($gameExe))) { throw "NFS11Remastered.exe was not found in $GameRoot" }
    $layout = $false
    foreach ($signature in @("GAMELOGIC", "CHARACTERS", "VEHICLES", "UI")) {
        if ([IO.Directory]::Exists((Join-Path $GameRoot $signature))) { $layout = $true; break }
    }
    if (-not $layout) { throw "No known HPR data signature was found" }

    $info = @{}
    foreach ($line in @(Get-Content -LiteralPath $infoPath)) {
        if ($line -match "^([^=]+)=(.*)$") { $info[$Matches[1]] = $Matches[2] }
    }
    if ($info["kind"] -ne "hpr-language-modes-powershell") { throw "Invalid package kind" }
    $expectedGameHash = Normalize-Hash $info["game_sha256"]
    $actualGameHash = Get-Sha256 $gameExe
    if ($actualGameHash -ne $expectedGameHash) {
        throw "Game executable SHA-256 does not match package.info; refusing to write"
    }
    $manifestHash = Get-Sha256 $manifestPath
    if ($manifestHash -ne (Normalize-Hash $info["manifest_sha256"])) {
        throw "modes.csv changed; refusing to use an unverified manifest"
    }
    if ($Uninstall -eq $false -and $script:ModeIds -notcontains $Mode) { throw "Unknown mode: $Mode" }

    # The package must be extracted outside the game folder.
    $gamePrefix = $GameRoot
    $separator = [string][IO.Path]::DirectorySeparatorChar
    if (-not ($gamePrefix.EndsWith($separator))) { $gamePrefix += $separator }
    if ($packageRoot -eq $GameRoot -or $packageRoot.StartsWith($gamePrefix, [StringComparison]::OrdinalIgnoreCase)) {
        throw "Extract the package outside the game folder"
    }

    $rows = @(Import-Csv -LiteralPath $manifestPath)
    if ($rows.Count -eq 0) { throw "modes.csv contains no targets" }
    $targetMap = @{}
    foreach ($row in $rows) {
        $relative = Normalize-Relative $row.Target
        if ($relative -match '^NFSMods_Persian(?:/|$)') { throw "Target is inside the mod-owned folder: $relative" }
        $key = $relative.ToLowerInvariant()
        if ($targetMap.ContainsKey($key)) { throw "Duplicate target: $relative" }
        $originalHash = Normalize-Hash $row.OriginalSha256 -AllowNull
        $modeMap = @{}
        foreach ($modeId in $script:ModeIds) {
            $property = $row.PSObject.Properties[$modeId]
            if ($null -eq $property) { throw "Missing CSV column: $modeId" }
            $cell = $property.Value
            if ([string]::IsNullOrWhiteSpace($cell) -or $cell -eq "-") {
                $modeMap[$modeId] = $null
                continue
            }
            $pair = $cell.Split([char]124)
            if ($pair.Count -ne 2) { throw "Invalid mode cell for ${relative}/${modeId}" }
            $sourceRelative = Normalize-Relative $pair[0]
            $sourceHash = Normalize-Hash $pair[1]
            $sourcePath = Get-SafeFullPath $packageRoot $sourceRelative
            Assert-NotReparse $sourcePath
            if (-not ([IO.File]::Exists($sourcePath))) { throw "Source is missing: $sourceRelative" }
            if ((Get-Sha256 $sourcePath) -ne $sourceHash) { throw "Source hash mismatch: $sourceRelative" }
            $modeMap[$modeId] = [pscustomobject]@{ Source = $sourceRelative; Hash = $sourceHash }
        }
        $targetMap[$key] = [pscustomobject]@{
            Key = $key; Relative = $relative; OriginalHash = $originalHash; Modes = $modeMap
        }
    }
    $targetOrder = @($targetMap.Keys | Sort-Object)

    $receiptBase = Get-SafeFullPath $GameRoot $script:ReceiptRelative
    $receiptCsv = $receiptBase + ".csv"
    $receiptInfo = $receiptBase + ".info"
    $backupRoot = Get-SafeFullPath $GameRoot $script:BackupRelative
    $receiptExists = [IO.File]::Exists($receiptCsv) -or [IO.File]::Exists($receiptInfo)
    if ($receiptExists -and (-not ([IO.File]::Exists($receiptCsv) -and [IO.File]::Exists($receiptInfo)))) {
        throw "PowerShell receipt is incomplete"
    }
    $receipt = $null
    $receiptMap = @{}
    if ($receiptExists) {
        $receipt = Read-Receipt $receiptCsv $receiptInfo
        if ($receipt.Meta["manifest_sha256"] -ne $manifestHash) { throw "The manifest changed; restore first" }
        if ($receipt.Meta["game_sha256"] -ne $actualGameHash) { throw "The game executable changed; refusing to continue" }
        if ($receipt.Meta.ContainsKey("current_mode") -and $script:ModeIds -notcontains $receipt.Meta["current_mode"]) {
            throw "Receipt has an invalid current mode"
        }
        foreach ($raw in $receipt.Rows) {
            $relative = Normalize-Relative $raw.Target
            $key = $relative.ToLowerInvariant()
            if ($receiptMap.ContainsKey($key)) { throw "Duplicate receipt target: $relative" }
            $receiptMap[$key] = $raw
        }
        if ($receiptMap.Count -ne $targetMap.Count) { throw "Receipt targets do not match modes.csv" }
        foreach ($key in $targetMap.Keys) {
            if (-not ($receiptMap.ContainsKey($key))) { throw "Receipt is missing target: $key" }
        }
    } else {
        if ($Uninstall) { throw "No PowerShell install receipt was found" }
        $pythonReceipt = Get-SafeFullPath $GameRoot "NFSMods_Persian/install_manifest.json"
        if ([IO.File]::Exists($pythonReceipt)) {
            throw "A Python installer receipt exists; uninstall that version first"
        }
    }

    # Build and validate every desired file before writing anything.
    $states = @{}
    $actions = @()
    foreach ($key in $targetOrder) {
        $item = $targetMap[$key]
        $targetPath = Get-SafeFullPath $GameRoot $item.Relative
        Assert-NotReparse $targetPath
        if ([IO.Directory]::Exists($targetPath)) { throw "Target is a directory: $($item.Relative)" }
        $targetExists = [IO.File]::Exists($targetPath)
        $currentHash = $null
        if ($targetExists) { $currentHash = Get-Sha256 $targetPath }
        $originallyExisted = $false
        $originalHash = $null
        $backupRelative = $null
        $backupPath = $null
        $installedHash = $null

        if ($null -ne $receipt) {
            $raw = $receiptMap[$key]
            $originallyExisted = ($raw.OriginallyExisted -eq "1")
            $originalHash = Normalize-Hash $raw.OriginalSha256 -AllowNull
            $installedHash = Normalize-Hash $raw.InstalledSha256 -AllowNull
            if ($raw.BackupRelative -eq "-") { $backupRelative = $null } else { $backupRelative = Normalize-Relative $raw.BackupRelative }
            if ($originallyExisted) {
                if ($null -eq $originalHash -or $null -eq $backupRelative -or -not $targetExists) {
                    throw "Original target or backup metadata is invalid: $($item.Relative)"
                }
            } else {
                if ($null -ne $originalHash -or $null -ne $backupRelative) { throw "Invalid new-file receipt: $($item.Relative)" }
            }
            if ($null -eq $installedHash) {
                if ($targetExists) { throw "Target changed after installation: $($item.Relative)" }
            } else {
                if (-not $targetExists -or $currentHash -ne $installedHash) { throw "Target changed after installation: $($item.Relative)" }
            }
            if ($originallyExisted) {
                $backupPath = Get-SafeFullPath $GameRoot $backupRelative
                Assert-Inside $backupPath $backupRoot
                Assert-NotReparse $backupPath
                if (-not ([IO.File]::Exists($backupPath)) -or (Get-Sha256 $backupPath) -ne $originalHash) {
                    throw "Backup is missing or hash mismatch: $backupRelative"
                }
            }
        } else {
            if ($targetExists -and $null -eq $item.OriginalHash) {
                throw "An original hash is required for an existing target: $($item.Relative)"
            }
            if ($null -ne $item.OriginalHash) {
                if (-not $targetExists -or $currentHash -ne $item.OriginalHash) {
                    throw "Original target is missing or changed: $($item.Relative)"
                }
            }
            $originallyExisted = $targetExists
            $originalHash = $currentHash
            if ($originallyExisted) {
                $backupRelative = $script:BackupRelative + "/" + $item.Relative
                $backupPath = Get-SafeFullPath $GameRoot $backupRelative
                if ([IO.Directory]::Exists($backupPath)) { throw "Backup path is a directory: $backupPath" }
                if ([IO.File]::Exists($backupPath)) {
                    $backupHash = Get-Sha256 $backupPath
                    if ($backupHash -ne $currentHash -or ($null -ne $item.OriginalHash -and $backupHash -ne $item.OriginalHash)) {
                        throw "Retained backup does not match the original: $backupPath"
                    }
                }
            }
        }

        $desiredSource = $null
        $desiredHash = $null
        if (-not $Uninstall) {
            $entry = $item.Modes[$Mode]
            if ($null -ne $entry) {
                $desiredSource = Get-SafeFullPath $packageRoot $entry.Source
                $desiredHash = $entry.Hash
            }
        }
        if ($null -eq $desiredSource -and $originallyExisted) {
            $desiredSource = $backupPath
            $desiredHash = $originalHash
        }
        if ($null -eq $desiredHash) {
            if ($targetExists) { $action = "remove" } else { $action = "unchanged" }
        } elseif (-not $targetExists -or $currentHash -ne $desiredHash) {
            $action = "replace"
        } else {
            $action = "unchanged"
        }
        $states[$key] = [pscustomobject]@{
            Key = $key; Relative = $item.Relative; TargetPath = $targetPath
            TargetExists = $targetExists; CurrentHash = $currentHash
            OriginallyExisted = $originallyExisted; OriginalHash = $originalHash
            BackupRelative = $backupRelative; BackupPath = $backupPath
            DesiredSource = $desiredSource; DesiredHash = $desiredHash
            Action = $action
        }
        $actions += [pscustomobject]@{ Target = $item.Relative; Action = $action }
    }

    $changeCount = @($actions | Where-Object { $_.Action -ne "unchanged" }).Count
    if (-not $Apply) {
        $actionName = "mode_switch"
        if ($Uninstall) { $actionName = "uninstall" }
        $result = [pscustomobject]@{
            status = "dry_run"; action = $actionName
            mode = $Mode; managed_targets = $targetOrder.Count; changes = $changeCount
        }
        if ($Detailed) { $result | Add-Member -NotePropertyName Actions -NotePropertyValue $actions }
        $result | ConvertTo-Json -Depth 5
        exit 0
    }

    $snapshotRoot = Join-Path ([IO.Path]::GetTempPath()) ("hpr-powershell-" + [Guid]::NewGuid().ToString("N"))
    [IO.Directory]::CreateDirectory($snapshotRoot) | Out-Null
    $snapshots = @{}
    $createdBackups = @()
    $oldReceiptCsvBytes = $null
    $oldReceiptInfoBytes = $null
    if ($receiptExists) {
        $oldReceiptCsvBytes = [IO.File]::ReadAllBytes($receiptCsv)
        $oldReceiptInfoBytes = [IO.File]::ReadAllBytes($receiptInfo)
    }
    try {
        $index = 0
        foreach ($key in $targetOrder) {
            $state = $states[$key]
            $currentNow = $null
            if ([IO.File]::Exists($state.TargetPath)) { $currentNow = Get-Sha256 $state.TargetPath }
            if ($currentNow -ne $state.CurrentHash) { throw "Target changed while preparing installation: $($state.Relative)" }
            if ($state.TargetExists) {
                $snapshot = Join-Path $snapshotRoot ("target-" + $index)
                [IO.File]::Copy($state.TargetPath, $snapshot, $false)
                $snapshots[$key] = $snapshot
            } else {
                $snapshots[$key] = $null
            }
            $index++
        }

        if (-not $Uninstall) {
            foreach ($key in $targetOrder) {
                $state = $states[$key]
                if ($state.OriginallyExisted -and -not ([IO.File]::Exists($state.BackupPath))) {
                    $createdBackups += $state.BackupPath
                    $snapshot = $snapshots[$state.Key]
                    if ($null -eq $snapshot) { throw "Original snapshot is missing: $($state.Relative)" }
                    Copy-Atomic $snapshot $state.BackupPath
                    if ((Get-Sha256 $state.BackupPath) -ne $state.OriginalHash) { throw "Backup verification failed: $($state.Relative)" }
                }
            }
        }
        foreach ($key in $targetOrder) {
            $state = $states[$key]
            if ($null -ne $state.DesiredSource -and (Get-Sha256 $state.DesiredSource) -ne $state.DesiredHash) {
                throw "Desired source changed during installation: $($state.Relative)"
            }
        }
        foreach ($key in $targetOrder) {
            $state = $states[$key]
            if ($state.Action -eq "unchanged") { continue }
            $currentNow = $null
            if ([IO.File]::Exists($state.TargetPath)) { $currentNow = Get-Sha256 $state.TargetPath }
            if ($currentNow -ne $state.CurrentHash) { throw "Target changed before writing: $($state.Relative)" }
            if ($null -eq $state.DesiredSource) {
                if ([IO.File]::Exists($state.TargetPath)) { [IO.File]::Delete($state.TargetPath) }
            } else {
                Copy-Atomic $state.DesiredSource $state.TargetPath
            }
        }
        foreach ($key in $targetOrder) {
            $state = $states[$key]
            if ($null -eq $state.DesiredHash) {
                if ([IO.File]::Exists($state.TargetPath)) { throw "File was not removed: $($state.Relative)" }
            } else {
                if (-not ([IO.File]::Exists($state.TargetPath)) -or (Get-Sha256 $state.TargetPath) -ne $state.DesiredHash) {
                    throw "Installed hash verification failed: $($state.Relative)"
                }
            }
        }

        if ($Uninstall) {
            $reportPath = Get-SafeFullPath $GameRoot "NFSMods_Persian/powershell_uninstall_report.txt"
            $report = "status=uninstalled`r`nrestored_files=$($targetOrder.Count)`r`nbackup_retained=true`r`n"
            Write-TextAtomic $reportPath $report
            if ([IO.File]::Exists($receiptCsv)) { [IO.File]::Delete($receiptCsv) }
            if ([IO.File]::Exists($receiptInfo)) { [IO.File]::Delete($receiptInfo) }
        } else {
            $receiptRows = @()
            foreach ($key in $targetOrder) {
                $state = $states[$key]
                $originalFlag = "0"
                if ($state.OriginallyExisted) { $originalFlag = "1" }
                $receiptRows += [pscustomobject]@{
                    Target = $state.Relative
                    OriginallyExisted = $originalFlag
                    OriginalSha256 = Nullable-Text $state.OriginalHash
                    BackupRelative = Nullable-Text $state.BackupRelative
                    InstalledSha256 = Nullable-Text $state.DesiredHash
                }
            }
            Write-CsvAtomic $receiptCsv $receiptRows
            $meta = @(
                "kind=hpr-language-modes-powershell",
                "manifest_sha256=$manifestHash",
                "game_sha256=$actualGameHash",
                "current_mode=$Mode"
            ) -join "`r`n"
            Write-TextAtomic $receiptInfo ($meta + "`r`n")
        }
    } catch {
        # Restore the receipt and every target snapshot before reporting failure.
        if ($receiptExists) {
            [IO.File]::WriteAllBytes($receiptCsv, $oldReceiptCsvBytes)
            [IO.File]::WriteAllBytes($receiptInfo, $oldReceiptInfoBytes)
        } else {
            if ([IO.File]::Exists($receiptCsv)) { [IO.File]::Delete($receiptCsv) }
            if ([IO.File]::Exists($receiptInfo)) { [IO.File]::Delete($receiptInfo) }
        }
        foreach ($key in @($snapshots.Keys)) {
            $state = $states[$key]
            $snapshot = $snapshots[$key]
            if ($null -eq $snapshot) {
                if ([IO.File]::Exists($state.TargetPath)) { [IO.File]::Delete($state.TargetPath) }
            } else {
                Copy-Atomic $snapshot $state.TargetPath
            }
        }
        foreach ($backup in $createdBackups) {
            if ([IO.File]::Exists($backup)) { [IO.File]::Delete($backup) }
        }
        throw
    } finally {
        if ([IO.Directory]::Exists($snapshotRoot)) {
            try { [IO.Directory]::Delete($snapshotRoot, $true) } catch { }
        }
    }

    $statusName = "applied"
    $actionName = "mode_switch"
    if ($Uninstall) { $statusName = "uninstalled"; $actionName = "uninstall" }
    $result = [pscustomobject]@{
        status = $statusName
        action = $actionName
        mode = $Mode; managed_targets = $targetOrder.Count; changes = $changeCount
        backup_retained = $true
    }
    $result | ConvertTo-Json -Depth 5
    exit 0
} catch {
    Write-Host ("ERROR: " + $_.Exception.Message) -ForegroundColor Red
    exit 2
}
