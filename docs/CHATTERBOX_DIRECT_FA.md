# Chatterbox Persian Expressive — بارگذاری مستقیم از Hugging Face (بدون دانلود وزن در ریپو/دراپ‌باکس/پی‌سی کاربر)

تاریخ: ۲۰۲۶-۱۲-۲۷ · وضعیت: **اتصال پیاده‌سازی شد؛ تست زنده تولید صدا در این محیط ممکن نشد** (مسدودی شبکه HF + نبود GPU + رم ناکافی — شواهد پایین). هیچ ادعای جعلی درباره صدای تولیدشده نیست.

## روش رسمی و درست بارگذاری (تأییدشده از README خود مدل)
مخزن `ramin-mahmoodi/Chatterbox-Persian-Expressive` فقط چک‌پوینت T3 ‏(`t3_fa_expressive.safetensors`، ‏2,143,989,752 بایت) + موتور و نمونه دارد و **config/tokenizer ندارد**؛ پس `from_pretrained("ramin-mahmoodi/…")` کار نمی‌کند. روش رسمیِ پشتیبانی‌شده:

```python
from chatterbox.mtl_tts import ChatterboxMultilingualTTS
from huggingface_hub import hf_hub_download
from safetensors.torch import load_file

model = ChatterboxMultilingualTTS.from_pretrained(device="cuda")   # پایه از ResembleAI/chatterbox
ckpt = hf_hub_download("ramin-mahmoodi/Chatterbox-Persian-Expressive",
                       "t3_fa_expressive.safetensors")               # فقط در کش HF
sd = load_file(ckpt, device="cpu")
sd = {k: v for k, v in sd.items() if not k.startswith("patched_model.")}
model.t3.load_state_dict(sd, strict=True)
wav = model.generate(text, language_id=None,           # language_id=None اجباری است
                     audio_prompt_path=ref_wav,        # ۵-۱۰ ثانیه رفرنس شخصیت (اختیاری)
                     exaggeration=0.55, cfg_weight=0.50, temperature=0.60, repetition_penalty=1.6)
```

این دقیقاً در `scripts/engines/chatterbox_engine.py` پیاده شده (با فیلتر خودکار پارامترهای پشتیبانی‌شده و لایه تلفظ جدا). دو نام فایل وزن (`t3_fa_expressive` و `t3_fa_commercial_mit`) یک blob یکسان‌اند (SHA-256 مشترک `6afe503b…e53847`)؛ آداپتور نام expressive را می‌گیرد.

## وزن‌های پایه لازم (از API رسمی ResembleAI/chatterbox)
چک‌پوینت فارسی فقط T3 را جایگزین می‌کند؛ این‌ها از مخزن پایه (MIT، عمومی، بدون گیت) در کش می‌آیند:
- `t3_mtl23ls_v3.safetensors` — 2,143,989,928 بایت (پایه‌ای که جایگزین می‌شود)
- `s3gen.safetensors` (وکودر) — 1,056,484,620 بایت
- `ve.safetensors` (انکودر گوینده) — 5,695,784 بایت + `conds.pt` و فایل‌های توکنایزر/گرافِم (~۲ مگابایت)

جمع کش اولین اجرا ≈ **۵٫۴ گیگابایت** (پایه + چک‌پوینت فارسی). اجراهای بعدی از کش استفاده می‌کنند (پایدار، در `HF_HOME` پیش‌فرض `~/.cache/huggingface`). هیچ وزنی در گیت‌هاب/دراپ‌باکس/ریپوی پروژه قرار نمی‌گیرد (`.gitignore` هم `*.safetensors` را مسدود می‌کند).

## وابستگی‌ها
از `requirements.txt` خود مدل: `chatterbox-tts, safetensors, soundfile, numpy, transformers, sentencepiece, num2fawords` + `torch` (نسخه CUDA توصیه‌شده) + `huggingface_hub`. موتور سازنده (`persian_tts_engine.py`) برای متن‌های بلند chunker و پردازش اضافه دارد؛ آداپتور ما مسیر vanilla رسمی را می‌رود و wrapper سازنده در ریپو موجود است.

## سخت‌افزار: اندازه‌گیری این محیط در برابر نیاز
| مورد | این محیط (اندازه‌گیری واقعی) | نیاز |
|---|---|---|
| Python | 3.11.2 ✅ | سازگار |
| torch / chatterbox-tts | نصب نیست ❌ | لازم (در محیط اجرا نصب می‌شود) |
| GPU | ندارد ❌ | CUDA با ≥۶GB VRAM توصیه‌شده (سازنده RTF≈0.35 روی GPU مدرن ادعا می‌کند) |
| RAM | ~۴GB ❌ | CPU-only حداقل ۱۶GB؛ روی GPU هم ۸GB+ راحت‌تر |
| دیسک آزاد | 13.7GB ✅ | کش ~۵٫۴GB |
| اینترنت به HF | **مسدود (TLS EOF)** ❌ | لازم برای دانلود اولیه کش |

## نتیجه تست واقعی در این محیط
- ✅ `py_compile` هر دو اسکریپت سالم.
- ✅ `--dry-run` ممیزی محیط + برنامه ۶ خط تست (خنثی، فوری، آرام، خشم، هیجان ورزشی، غم) را چاپ کرد؛ هیچ وزنی دانلود نشد.
- ❌ تلاش واقعی `hf_hub_download(…/LICENSE)`: پنج تلاش با خطای `TLS/SSL connection has been closed (EOF)` و در نهایت `LocalEntryNotFoundError` — پروکسی این محیط huggingface.co را می‌بندد. حتی اگر شبکه باز بود، رم ~۴GB برای این مدل کافی نیست؛ پس **تولید صدای زنده اینجا انجام نشده است**.

## قابلیت‌های دوبله و محدودیت‌های صادقانه
- **تلفظ فارسی**: هدف اصلی چک‌پوینت (آموزش روی ~۴۶۵ ساعت فارسی)؛ اعراب اختیاری پشتیبانی می‌شود ولی پیش‌فرض سازنده هم متن تمیز است (auto_ezafe=False) — هم‌راستا با قانون پروژه ما (املای نمایشی تمیز، تلفظ در لایه جدا).
- **چند شخصیت مرد/زن**: ذاتیِ مدل نیست؛ با کلونینگ صفر-شات از رفرنس ۵-۱۰ ثانیه‌ای هر شخصیت ساخته می‌شود (هویت ثابت با رفرنس ثابت). بدون رفرنس، صدای پیش‌فرض پایه خوانده می‌شود.
- **احساسات**: تگ discrete ندارد؛ شدت اجرا با `exaggeration` ‏(0.35 رسمی ← 0.70 نمایشی/فریاد) + لحن رفرنس + نقطه‌گذاری متن. «بازیگری» واقعی به کیفیت رفرنس وابسته است — باید با نمونه واقعی سنجیده شود.
- **خروجی**: WAV ‏24kHz آماده خط لوله بازی ✅. متن بلند: مسیر vanilla برای جمله‌های کوتاه دیالوگ مناسب است؛ برای پاراگراف بلند از chunker موتور سازنده (`chunk_persian_paragraphs`) استفاده شود.

## مجوز و هزینه
هر دو مخزن **MIT** (چک‌پوینت فارسی: Copyright Ramin Mahmoodi؛ پایه: ResembleAI) — استفاده و انتشار با حفظ اخطارها مجاز. دانلود از HF برای مخزن عمومی رایگان است و توکن لازم نیست (`gated=false`)؛ اگر روزی گیت شد، توکن فقط از env ‏`HF_TOKEN` خوانده می‌شود و هرگز در کد/لاگ نمی‌آید. هزینه اجرا = سخت‌افزار خودتان.

## ساده‌ترین جایگزین وقتی محیط شبکه HF را می‌بندد
۱) **همان اسکریپت در محیط با اینترنت آزاد** (هر سندباکس/سرور/پی‌سی با پایتون): `pip install chatterbox-tts …` سپس `python scripts\engines\generate_chatterbox_samples.py` — وزن‌ها خودکار در کش HF می‌روند و نمونه‌ها در `work/output/tests/chatterbox/` ساخته می‌شوند.
۲) برای فقط گوش‌دادن بدون اجرا: فضای رسمی سازنده `hugging-apps/chatterbox-persian-expressive` روی HF و ۶ نمونه WAV داخل خود مخزن اصلی.
۳) در همین محیط مسدود: معماری قبلی دست‌نخورده است و Piper فقط fallback می‌ماند (جایگزین این موتور اعلام نمی‌شود).

## اقدام بعدی
در یک محیط با اینترنت آزاد و GPU (یا CPU با رم کافی)، ممیزی + تولید نمونه را اجرا کنید؛ خروجی `manifest.json` + WAVها مبنای تصمیم نهایی است. **تا وقتی نمونه واقعی شنیده نشده، این موتور «تأییدشده» اعلام نمی‌شود و دوبله انبوه شروع نمی‌شود.**
