<#
    DGR_Extract_Text.ps1  -  استخراج متن انگلیسی بازی Days Gone (Remastered)
    ---------------------------------------------------------------------
    این اسکریپت متن دیالوگ‌ها (زیرنویس‌ها) را از فایل اصلی بازی بیرون می‌کشد و
    یک فایل متنی به نام  DGR_SUBTITLES_EN.jsonl  می‌سازد که برای ترجمه به فارسی
    دراپ‌باکس آپلود می‌شود. هیچ برنامه‌ای لازم نیست نصب شود (نه پایتون، نه نود).

    اجرا:  راست‌کلیک روی فایل » Run with PowerShell
    یا:    powershell -ExecutionPolicy Bypass -File .\DGR_Extract_Text.ps1
#>
[CmdletBinding()]
param(
    [string]$GameDir = '',
    [string]$OutFile = "$PSScriptRoot\DGR_SUBTITLES_EN.jsonl",
    [switch]$IncludeCompressed
)

$ErrorActionPreference = 'Stop'
$FooterMagic = 0x5A6F12E1

function Find-GameDir {
    if ($GameDir -and (Test-Path $GameDir)) { return (Resolve-Path $GameDir).Path }
    $candidates = @(
        'C:\Games\Days Gone',
        'C:\Games\DaysGone',
        'D:\Games\Days Gone',
        'C:\Program Files (x86)\Steam\steamapps\common\Days Gone',
        'C:\Program Files\Steam\steamapps\common\Days Gone',
        'D:\SteamLibrary\steamapps\common\Days Gone',
        'E:\SteamLibrary\steamapps\common\Days Gone'
    )
    foreach ($c in $candidates) { if (Test-Path (Join-Path $c 'BendGame\Content\Paks')) { return $c } }
    throw "پوشه‌ی بازی پیدا نشد. مسیر را با پارامتر -GameDir بدهید، مثلاً: -GameDir 'C:\Games\Days Gone'"
}

# ---------------------------------------------------------------- Oodle (oo2core)
$script:OodleReady = $false
function Initialize-Oodle([string]$gameDir) {
    $dlls = @()
    $bin = Join-Path $gameDir 'BendGame\Binaries\Win64'
    if (Test-Path $bin) { $dlls = Get-ChildItem $bin -Filter 'oo2core*.dll' -ErrorAction SilentlyContinue | Sort-Object Name -Descending }
    if (-not $dlls) { return $false }
    $dll = $dlls[0].FullName
    $cs = @'
using System;
using System.Runtime.InteropServices;
public static class OodlePak {
    [DllImport("kernel32", SetLastError=true, CharSet=CharSet.Ansi)]
    static extern IntPtr LoadLibrary(string name);
    [DllImport("kernel32", SetLastError=true, CharSet=CharSet.Ansi)]
    static extern IntPtr GetProcAddress(IntPtr h, string name);
    [UnmanagedFunctionPointer(CallingConvention.Cdecl)]
    delegate int DecompressFn(IntPtr comp, long compSize, IntPtr raw, long rawSize,
        int fuzz, int crc, int verbose, IntPtr dstBase, long e,
        IntPtr cb, IntPtr cbCtx, IntPtr scratch, long scratchSize, int phase);
    static DecompressFn _dec;
    public static string Error = "";
    public static bool Load(string path) {
        IntPtr h = LoadLibrary(path);
        if (h == IntPtr.Zero) { Error = "LoadLibrary failed"; return false; }
        IntPtr p = GetProcAddress(h, "OodleLZ_Decompress");
        if (p == IntPtr.Zero) { Error = "OodleLZ_Decompress not found"; return false; }
        _dec = (DecompressFn)Marshal.GetDelegateForFunctionPointer(p, typeof(DecompressFn));
        return true;
    }
    public static byte[] Decompress(byte[] input, int inputLen, int rawLen) {
        IntPtr c = Marshal.AllocHGlobal(inputLen);
        IntPtr r = Marshal.AllocHGlobal(rawLen);
        try {
            Marshal.Copy(input, 0, c, inputLen);
            int got = _dec(c, inputLen, r, rawLen, 0, 0, 0, IntPtr.Zero, 0, IntPtr.Zero, IntPtr.Zero, IntPtr.Zero, 0, 3);
            if (got <= 0) return null;
            byte[] outBuf = new byte[got];
            Marshal.Copy(r, outBuf, 0, got);
            return outBuf;
        } finally { Marshal.FreeHGlobal(c); Marshal.FreeHGlobal(r); }
    }
}
'@
    try {
        Add-Type -TypeDefinition $cs -ErrorAction Stop
        if ([OodlePak]::Load($dll)) { $script:OodleReady = $true; Write-Host "  Oodle: $dll" -ForegroundColor DarkGray }
        else { Write-Warning "Oodle بارگذاری نشد: $([OodlePak]::Error)" }
    } catch { Write-Warning "Oodle: $_" }
    return $script:OodleReady
}

# ---------------------------------------------------------------- pak reader
function Read-PakIndex([string]$path) {
    $fs = [System.IO.File]::Open($path, 'Open', 'Read', 'ReadWrite')
    try {
        $br = New-Object System.IO.BinaryReader($fs)
        $len = $fs.Length
        $tailLen = [Math]::Min(4096, $len)
        $fs.Position = $len - $tailLen
        $tail = $br.ReadBytes([int]$tailLen)
        $found = -1
        for ($i = $tailLen - 4; $i -ge 0; $i--) {
            if ($tail[$i] -eq 0xE1 -and $tail[$i+1] -eq 0x12 -and $tail[$i+2] -eq 0x6F -and $tail[$i+3] -eq 0x5A) { $found = $i; break }
        }
        if ($found -lt 0) { throw "فایل pak نیست: $path" }
        $fs.Position = $len - $tailLen + $found
        $null = $br.ReadUInt32()          # magic
        $version = $br.ReadInt32()
        $indexOff = $br.ReadInt64()
        $indexSize = $br.ReadInt64()

        $fs.Position = $indexOff
        $mount = Read-FString $br
        $count = $br.ReadInt32()
        $entries = New-Object System.Collections.Generic.List[object]
        for ($n = 0; $n -lt $count; $n++) {
            $name = Read-FString $br
            $off = $br.ReadInt64()
            $size = $br.ReadInt64()
            $usize = $br.ReadInt64()
            $method = $br.ReadInt32()
            $null = $br.ReadBytes(20)      # sha1
            $blocks = @()
            if ($method -ne 0) {
                $nb = $br.ReadInt32()
                for ($b = 0; $b -lt $nb; $b++) {
                    $bs = $br.ReadInt64(); $be = $br.ReadInt64()
                    $blocks += ,@($bs, $be)
                }
            }
            $flags = $br.ReadByte()
            $bsize = $br.ReadUInt32()
            $entries.Add([pscustomobject]@{ Name=$name; Offset=$off; Size=$size; USize=$usize;
                        Method=$method; Blocks=$blocks; Flags=$flags; BlockSize=$bsize })
        }
        return [pscustomobject]@{ Mount=$mount; Version=$version; Entries=$entries }
    } finally { $fs.Dispose() }
}

function Read-FString($br) {
    $n = $br.ReadInt32()
    if ($n -eq 0) { return '' }
    if ($n -lt 0) {
        $n = -$n
        $bytes = $br.ReadBytes($n * 2)
        return [System.Text.Encoding]::Unicode.GetString($bytes, 0, ($n - 1) * 2)
    } else {
        $bytes = $br.ReadBytes($n)
        return [System.Text.Encoding]::ASCII.GetString($bytes, 0, $n - 1)
    }
}

function Get-PakEntryBytes($fs, $entry) {
    $hs = 8 + 8 + 8 + 4 + 20 + 1 + 4
    if ($entry.Method -ne 0) { $hs += 4 + 16 * $entry.Blocks.Count }
    if ($entry.Method -eq 0) {
        $fs.Position = $entry.Offset + $hs
        $buf = New-Object byte[] $entry.Size
        $null = $fs.Read($buf, 0, $entry.Size)
        return $buf
    }
    if (-not $script:OodleReady) { return $null }
    $base = $entry.Blocks[0][0]
    $outSize = [int]$entry.USize
    $out = New-Object byte[] $outSize
    $written = 0
    foreach ($blk in $entry.Blocks) {
        $start = $entry.Offset + $hs + ($blk[0] - $base)
        $clen = [int]($blk[1] - $blk[0])
        $fs.Position = $start
        $comp = New-Object byte[] $clen
        $null = $fs.Read($comp, 0, $clen)
        $want = [Math]::Min([int]$entry.BlockSize, $outSize - $written)
        $raw = [OodlePak]::Decompress($comp, $clen, $want)
        if ($null -eq $raw) { return $null }
        [Array]::Copy($raw, 0, $out, $written, $raw.Length)
        $written += $raw.Length
    }
    return $out
}

function Convert-SubtitleJson([byte[]]$bytes) {
    # فایل‌ها UTF-16 با BOM هستند
    $txt = $null
    if ($bytes.Length -ge 2 -and $bytes[0] -eq 0xFF -and $bytes[1] -eq 0xFE) {
        $txt = [System.Text.Encoding]::Unicode.GetString($bytes, 2, $bytes.Length - 2)
    } else {
        $txt = [System.Text.Encoding]::UTF8.GetString($bytes)
    }
    $txt = $txt.TrimEnd([char]0, [char]0xFFFD)
    try { $j = $txt | ConvertFrom-Json } catch { return $null }
    if (-not $j.lines) { return $null }
    $parts = @()
    foreach ($l in $j.lines) { if ($l.text) { $parts += [string]$l.text } }
    if ($parts.Count -eq 0) { return $null }
    return [pscustomobject]@{
        Type    = [string]$j.type
        Start   = [string]$j.lines[0].start
        Stop    = [string]$j.lines[$j.lines.Count - 1].stop
        Text    = ($parts -join ' ')
    }
}

# ---------------------------------------------------------------- main
Write-Host ''
Write-Host '=== Days Gone - استخراج متن دیالوگ (انگلیسی) ===' -ForegroundColor Cyan
$game = Find-GameDir
Write-Host "پوشه‌ی بازی: $game"

$pakDir = Join-Path $game 'BendGame\Content\Paks'
$pakList = Get-ChildItem $pakDir -Filter '*.pak' -File | Sort-Object Length -Descending
if (-not $pakList) { throw "هیچ فایل pak پیدا نشد در $pakDir" }

$null = Initialize-Oodle $game
$sw = [System.Diagnostics.Stopwatch]::StartNew()
$out = New-Object System.Collections.Generic.List[string]
$total = 0; $skipped = 0; $seen = @{}

foreach ($pak in $pakList) {
    # فقط پاک‌هایی را باز می‌کنیم که احتمال زیرنویس انگلیسی دارند
    $idx = $null
    try { $idx = Read-PakIndex $pak.FullName } catch { continue }
    $cand = @($idx.Entries | Where-Object {
        $_.Name -like '*Audio/vx/en*/subtitle/*' -or $_.Name -like '*Audio/vx/eng/subtitle/*' })
    if (-not $cand -or $cand.Count -eq 0) { continue }
    Write-Host ("  {0}: {1} زیرنویس انگلیسی" -f $pak.Name, $cand.Count) -ForegroundColor Green

    $fs = $null
    try {
        $fs = [System.IO.File]::Open($pak.FullName, 'Open', 'Read', 'ReadWrite')
        $i = 0
        foreach ($e in $cand) {
            $i++
            if (($i % 2000) -eq 0) { Write-Host ("     {0}/{1}" -f $i, $cand.Count) -ForegroundColor DarkGray }
            $id = [System.IO.Path]::GetFileNameWithoutExtension($e.Name)
            if ($seen.ContainsKey($id)) { continue }
            $bytes = Get-PakEntryBytes $fs $e
            if ($null -eq $bytes) { $skipped++; continue }
            $sub = Convert-SubtitleJson $bytes
            if ($null -eq $sub) { continue }
            $seen[$id] = 1
            $line = [pscustomobject]@{ id=$id; type=$sub.Type; start=$sub.Start; stop=$sub.Stop; en=$sub.Text }
            $out.Add(($line | ConvertTo-Json -Compress))
            $total++
        }
    } catch { Write-Warning "خطا در $($pak.Name): $_" }
    finally { if ($fs) { $fs.Dispose() } }
    if ($pak.Length -gt 20GB) { break }
}

if ($out.Count -eq 0) {
    Write-Warning 'هیچ زیرنویس انگلیسی پیدا نشد. لطفاً متن خطا را برای من بفرستید.'
    return
}
[System.IO.File]::WriteAllLines($OutFile, $out, (New-Object System.Text.UTF8Encoding($true)))
$sw.Stop()
Write-Host ''
Write-Host ("انجام شد: {0} خط دیالوگ در {1} ثانیه" -f $total, [int]$sw.Elapsed.TotalSeconds) -ForegroundColor Cyan
if ($skipped -gt 0) {
    Write-Host ("{0} فایل فشرده‌شده خوانده نشد (Oodle در دسترس نبود). با اجرای دوباره تلاش می‌شود." -f $skipped) -ForegroundColor Yellow
}
Write-Host "فایل خروجی: $OutFile"
Write-Host 'این فایل را دراپ‌باکس در پوشه Games\DGR\Upload بگذارید.' -ForegroundColor Yellow
