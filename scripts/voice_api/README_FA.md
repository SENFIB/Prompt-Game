# موتورهای آنلاین صدا (voice_api)

این پوشه موتورهای TTS آنلاین را کنار موتورهای آفلاین موجود پروژه نگه می‌دارد.
**موتور Chatterbox در `scripts/engines/` دست‌نخورده باقی مانده است**؛ Cilla یک موتور
جدیدِ قابل‌انتخاب است، نه جایگزین هیچ‌کدام از موتورهای قبلی.

## انتخاب موتور

`pipeline.py` زنجیره پیش‌فرض را می‌سازد: **Cilla Lite → Cilla Mini → Piper (آفلاین)**.
CAMB و ElevenLabs فقط با فعال‌سازی صریح کاربر (کلید + تأیید پلن) وارد زنجیره می‌شوند.

## Cilla (Oncilla AI) — مشخصات تأییدشده از مستندات رسمی

- مستندات: https://app.oncillaai.com/docs — پایه API: `https://api.oncillaai.com`
- احراز هویت: هدر `x-api-key: cilla_...` (یا Bearer)؛ کلید **فقط** از متغیر محیطی
  `CILLA_API_KEY` خوانده می‌شود و هرگز در سورس، لاگ یا گیت نوشته نمی‌شود.
- مدل‌ها: `cilla-lite` (همان **Cilla Lite v2**، بهترین کیفیت، ۱ کردیت/کاراکتر) و
  `cilla-mini` (سریع‌تر، ۰٫۷ کردیت/کاراکتر). در مستندات رسمی شناسه جداگانه «-v2» وجود ندارد؛
  مدل Lite همان v2 میزبانی‌شده است.
- صداها (هر دو مدل): زن‌ها `parisa, mana, mahtab, neda` — مردها `milad, shahin`
- `POST /v1/tts` خروجی WAV ‏24kHz مونو 16بیت می‌دهد؛ فیلد ناشناخته = خطای 400
  (فقط فیلدهای مستند فرستاده می‌شوند: model, voice_id, text, temperature, output_format
  و درون متن تگ‌های احساس/مکث).
- مانده کردیت و پلن: `GET /v1/usage` (رایگان) — قبل از تولید گروهی حتماً چک شود.
- پلن رایگان: ۱۰٬۰۰۰ کردیت/ماه، **۱ درخواست هم‌زمان**، **فقط غیرتجاری**.
  انتشار تجاری بازی نیازمند پلن پولی (Starter به بالا) یا اجازه کتبی است.
  خروجی‌های این سرویس طبق سایت سازنده واترمارک نامحسوس دارند.

## نگاشت شخصیت ← صدا (بر اساس داده‌های موجود دوبله)

جنس خط در `dub_script.json` معتبر است؛ شخصیت فقط وقتی استفاده می‌شود که با جنس خط سازگار باشد:

| شخصیت | صدای Cilla |
|---|---|
| female_formal | parisa |
| female_expressive | mana |
| male_calm | milad |
| male_epic / male_drama | shahin |
| fallback (ناسازگاری جنس/شخصیت) | زن: mahtab — مرد: milad |

## نگاشت احساس (موجود پروژه ← تحویل Cilla)

API فقط تگ‌های `[happy]`، `[angry]`، `[sad]` (با شدت اختیاری مثل `[angry:0.9]`) و
`[pause 0.4s]` را پشتیبانی می‌کند. ترس/اضطراب/تعجب/فوریت تگ بومی ندارند و تقریب زده می‌شوند:

| احساس پروژه | تحویل Cilla |
|---|---|
| calm_conversation | خنثی، دما ۰٫۳۰ |
| confidence_authority | خنثی، دما ۰٫۲۵ (ثابت‌تر و محکم‌تر) |
| urgency_tension | `[angry]` با شدت ۰٫۸–۰٫۹ + مکث ۰٫۳ ثانیه بین بخش‌ها، دما ۰٫۵۰ |
| happiness_excitement | `[happy:0.85]`، دما ۰٫۴۵ |
| surprise_shock | روایت خنثی + سؤال پایانی با `[happy:0.7]` (تقریب) |

## اجرا

```powershell
# ویندوز (PowerShell) — ساخت کلید: https://app.oncillaai.com/keys
$env:CILLA_API_KEY = "cilla_..."
python scripts\voice_api\generate_cilla_dialogue_test.py
```

```bash
# لینوکس/CI
export CILLA_API_KEY="cilla_..."
python3 scripts/voice_api/generate_cilla_dialogue_test.py --dry-run   # بدون کلید و شبکه
python3 scripts/voice_api/generate_cilla_dialogue_test.py             # تست واقعی ۵ خط پروژه
python3 scripts/voice_api/generate_cilla_samples.py                   # ماتریس ۶ صدا × احساسات
python3 scripts/voice_api/test_offline.py                             # تست آفلاین آداپتور (شبکه/کلید واقعی نمی‌خواهد)
```

در GitHub Actions کلید از **Repository secret** با نام `CILLA_API_KEY` خوانده می‌شود
(Settings → Secrets and variables → Actions). هرگز کلید را در فایل کامیت نکنید؛
`.env` در `.gitignore` است و `.env.example` فقط الگو است.

## خروجی تست دیالوگ واقعی

`generate_cilla_dialogue_test.py` پنج خط موجود پروژه (یکی از هر برچسب احساسی) را با
Cilla Lite v2 تولید می‌کند، همه خروجی‌ها را به‌عنوان WAV ‏24kHz مونو بررسی می‌کند و در
`work/output/tests/cilla_dialogue/` می‌گذارد: پنج WAV تکی، فایل مقایسه‌ای، `manifest.json`
و `report.md`. اگر کلید نباشد، به‌جای حدس‌زدن، `STATUS.md` با دستورالعمل دقیق تنظیم کلید نوشته می‌شود.
