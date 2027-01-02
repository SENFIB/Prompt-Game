# download_chatterbox_persian.ps1
# دانلود کامل مخزن Chatterbox-Persian-Expressive از HuggingFace روی ویندوز — بدون نیاز به پایتون.
# هر فایل از نظر اندازه و (در صورت موجود بودن) SHA-256 راستی‌آزمایی می‌شود.
# دو فایل وزن در مخزن اصلی یک محتوای یکسان‌اند؛ فقط یک بار دانلود و سپس کپی می‌شوند.
$ErrorActionPreference = "Stop"
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch {}

$Base = "https://huggingface.co/ramin-mahmoodi/Chatterbox-Persian-Expressive/resolve/main"
$OutDir = Join-Path $PSScriptRoot "Chatterbox-Persian-Expressive"
New-Item -ItemType Directory -Force -Path $OutDir, (Join-Path $OutDir "samples") | Out-Null

# مسیر، حجم مورد انتظار، SHA-256 (خالی = فقط حجم چک می‌شود)
$Files = @(
  @{ Path = ".gitattributes";                        Size = 1932;       Sha = "" },
  @{ Path = "LICENSE";                               Size = 1071;       Sha = "" },
  @{ Path = "README.md";                             Size = 9627;       Sha = "" },
  @{ Path = "persian_tts_engine.py";                 Size = 13425;      Sha = "" },
  @{ Path = "requirements.txt";                      Size = 82;         Sha = "" },
  @{ Path = "samples/samples_manifest.json";         Size = 4921;       Sha = "" },
  @{ Path = "samples/01_mana_cinema.wav";            Size = 450766;     Sha = "fa5e41c2185283833f09fb7d84888a3a2b62bb4eef06e0069138205ffc51adeb" },
  @{ Path = "samples/02_tahami_long_ezafe.wav";      Size = 1430956;    Sha = "486bc585d2e074a01df76efa70b5b662fa324e87e98046d2e29393835b3348f3" },
  @{ Path = "samples/03_medghalchi_epic.wav";        Size = 447352;     Sha = "e527c9011d01a469a236ae0201da9e5f9ff3686be84dfde7862c2a758cb4ed4b" },
  @{ Path = "samples/04_yakideh_drama.wav";          Size = 345400;     Sha = "c1815cc540024f1fce834bbf97eb1523983895852f450b66f1a1e01e6e86737e" },
  @{ Path = "samples/05_shokoofandeh_expressive.wav";Size = 401028;     Sha = "b192d443fbf458316b5456b85bdd9057d17ab4fe5e98904821a9dc009c08c083" },
  @{ Path = "samples/06_conversational_numbers.wav";Size = 452622;     Sha = "6c5af2cb9c8110ae9e54edf48eb018fa16c148845a0c59bfd872cb62dffa1ef3" },
  @{ Path = "t3_fa_expressive.safetensors";          Size = 2143989752; Sha = "6afe503b1b1202633ecaa3bc931358c26769d3532775cd4df1020ff014e53847" }
)

function Get-FileSha256($Path) { (Get-FileHash -Algorithm SHA256 -Path $Path).Hash.ToLower() }

function Download-One($Rel, $Dest, $ExpectedSize) {
  $Url = "$Base/$Rel"
  Write-Host "دانلود: $Rel ..."
  if (Get-Command curl.exe -ErrorAction SilentlyContinue) {
    & curl.exe -L --fail --retry 3 -o $Dest $Url
    if ($LASTEXITCODE -ne 0) { throw "دانلود $Rel با curl ناموفق بود." }
  } else {
    Invoke-WebRequest -Uri $Url -OutFile $Dest
  }
  $Actual = (Get-Item $Dest).Length
  if ($Actual -ne $ExpectedSize) { throw "حجم $Rel اشتباه است: $Actual به‌جای $ExpectedSize" }
}

$fail = 0
foreach ($f in $Files) {
  $dest = Join-Path $OutDir $f.Path
  New-Item -ItemType Directory -Force -Path (Split-Path $dest) | Out-Null
  if ((Test-Path $dest) -and ((Get-Item $dest).Length -eq $f.Size) -and
      ($f.Sha -eq "" -or (Get-FileSha256 $dest) -eq $f.Sha)) {
    Write-Host "موجود و سالم است، رد می‌شود: $($f.Path)"
    continue
  }
  try {
    Download-One $f.Path $dest $f.Size
    if ($f.Sha -ne "") {
      $h = Get-FileSha256 $dest
      if ($h -ne $f.Sha) { throw "SHA-256 برای $($f.Path) مطابق نیست: $h" }
    }
    Write-Host "تأیید شد: $($f.Path) ($($f.Size) بایت)"
  } catch {
    $fail++
    Write-Host "خطا در $($f.Path): $_"
  }
}

# وزن تکراری: همان محتوا با نام دوم (در مخزن اصلی SHA یکسان دارد)
$srcW = Join-Path $OutDir "t3_fa_expressive.safetensors"
$dstW = Join-Path $OutDir "t3_fa_commercial_mit.safetensors"
if ((Test-Path $srcW) -and ((Get-Item $srcW).Length -eq 2143989752)) {
  Copy-Item $srcW $dstW -Force
  if ((Get-FileSha256 $dstW) -eq "6afe503b1b1202633ecaa3bc931358c26769d3532775cd4df1020ff014e53847") {
    Write-Host "تأیید شد: t3_fa_commercial_mit.safetensors (کپی از expressive، SHA یکسان)"
  } else { $fail++; Write-Host "خطا در کپی وزن دوم." }
}

Write-Host ""
if ($fail -eq 0) {
  Write-Host "همه فایل‌ها دانلود و راستی‌آزمایی شدند. پوشه خروجی: $OutDir"
} else {
  Write-Host "هشدار: $fail فایل خطا داشت. اسکریپت را دوباره اجرا کنید (فایل‌های سالم رد می‌شوند)."
}

# آپلود اختیاری وزن در GitHub Release (اگر gh نصب و لاگین باشد)
if ((Get-Command gh -ErrorAction SilentlyContinue) -and (Test-Path $srcW)) {
  $ans = Read-Host "آیا وزن در GitHub Release با نام chatterbox-persian-expressive-v1 آپلود شود؟ (y/n)"
  if ($ans -eq "y") {
    gh release create chatterbox-persian-expressive-v1 $srcW `
      --title "Chatterbox Persian Expressive (MIT)" `
      --notes "Persian Chatterbox T3 checkpoint (MIT, Ramin Mahmoodi). sha256 6afe503b1b1202633ecaa3bc931358c26769d3532775cd4df1020ff014e53847. Source: https://huggingface.co/ramin-mahmoodi/Chatterbox-Persian-Expressive"
    if ($LASTEXITCODE -ne 0) {
      Write-Host "ریلیز از قبل هست؛ وزن به همان ریلیز اضافه می‌شود..."
      gh release upload chatterbox-persian-expressive-v1 $srcW
    }
    Write-Host "آپلود Release انجام شد."
  }
} else {
  Write-Host "برای آپلود در Release: یا GitHub CLI (gh) را نصب و gh auth login کنید و دوباره اسکریپت را اجرا کنید،"
  Write-Host "یا فایل وزن را در صفحه Release ریپو با drag & drop آپلود کنید."
}
Write-Host "تمام."
