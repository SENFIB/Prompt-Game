@echo off
chcp 65001 >nul
setlocal EnableDelayedExpansion
title Persian Voice Engines Installer v2 (multi-engine)
echo ============================================================
echo  نصب‌کننده چندموتوره صدای فارسی - مرحله‌ای و قابل انتخاب
echo  هیچ هزینه‌ای ندارد. مراحل سنگین (OmniVoice) جدا هستند.
echo ============================================================
cd /d "%~dp0"
set MODELS=%~dp0..\..\work\voice_engine\models
if not exist "%MODELS%" mkdir "%MODELS%"

echo [1] Python + بسته‌های سبک (piper, sherpa-onnx, edge-tts)...
python --version >nul 2>&1 || ( echo پایتون نیست: https://www.python.org/downloads را نصب کنید (تیک PATH) & pause & exit /b 1 )
python -m pip install --upgrade piper-tts sherpa-onnx edge-tts soundfile numpy scipy
if errorlevel 1 ( echo نصب بسته‌ها خطا داد. اینترنت را چک کنید. & pause & exit /b 1 )

echo [2] دانلود مدل‌های فارسی sherpa-onnx از گیت‌هاب (amir, haaniye زن, ganji, reza, matcha)...
set SH=https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models
for %%M in (vits-piper-fa_IR-amir-medium vits-piper-fa-haaniye_low vits-piper-fa_IR-ganji-medium vits-piper-fa_IR-reza_ibrahim-medium matcha-tts-fa_en-musa matcha-tts-fa_en-khadijah) do (
  if not exist "%MODELS%\%%M.tar.bz2" (
    echo  دانلود %%M ...
    powershell -NoProfile -Command "Invoke-WebRequest '%SH%/%%M.tar.bz2' -OutFile '%MODELS%\%%M.tar.bz2'"
  )
)
powershell -NoProfile -Command "Get-ChildItem '%MODELS%\*.tar.bz2' | ForEach-Object { tar -xjf $_.FullName -C '%MODELS%' }"

echo [3] مدل Mana از HuggingFace (اختياري، ~۶۰MB)...
if not exist "%MODELS%\fa_IR-mana-medium.onnx" (
  powershell -NoProfile -Command "Invoke-WebRequest 'https://huggingface.co/MahtaFetrat/Mana-Persian-Piper/resolve/main/fa_IR-mana-medium.onnx' -OutFile '%MODELS%\fa_IR-mana-medium.onnx'; Invoke-WebRequest 'https://huggingface.co/MahtaFetrat/Mana-Persian-Piper/resolve/main/fa_IR-mana-medium.onnx.json' -OutFile '%MODELS%\fa_IR-mana-medium.onnx.json'"
)

echo [4] کلونینگ: OmniVoice + پروژه Persian Voice Cloning Studio (F5 فارسی)...
echo     این مرحله سنگین است (torch ~ چند گیگ). برای ادامه Y بزنید، وگرنه رد می‌شود:
set /p ANS=ادامه با نصب OmniVoice/F5؟ (y/n)
if /i "%ANS%"=="y" (
  python -m pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu128
  python -m pip install omnivoice
  if not exist "%~dp0voice-cloning" git clone https://github.com/Ahmadreza-Merikh/voice-cloning.git "%~dp0voice-cloning"
  echo  برای دانلود وزن‌های F5 فارسی: cd voice-cloning ^&^& python scripts\download_models.py
)

echo [5] تولید نمونه همه موتورها...
python "%~dp0generate_engine_samples.py"

echo ============================================================
echo  تمام شد. فایل مقایسه: work\output\tests\engines\all\comparison_all.wav
echo  موتورهای ردشده با دلیل در manifest.json همان پوشه هستند.
echo ============================================================
pause
