#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
generate_chatterbox_samples.py — تست واقعی Chatterbox فارسی مستقیم از HF.

اجرا در محیطی که اینترنت آزاد + پایتون/تورچ دارد:
  pip install chatterbox-tts safetensors soundfile huggingface_hub
  python scripts\\engines\\generate_chatterbox_samples.py            # تولید نمونه‌ها
  python scripts\\engines\\generate_chatterbox_samples.py --dry-run  # فقط ممیزی محیط + برنامه

--dry-run: سازگاری محیط (پایتون/تورچ/CUDA/رم/دیسک/دسترسی HF) و برنامه تست را چاپ می‌کند؛
هیچ وزنی دانلود نمی‌شود. اجرای عادی: وزن‌ها فقط در کش HF ‏(HF_HOME) می‌روند و
نمونه‌ها در work/output/tests/chatterbox/ نوشته می‌شوند. توکن (در صورت نیاز):
فقط از env ‏HF_TOKEN — مخزن عمومی و بدون گیت است و توکن لازم ندارد.
"""
import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)

# (نام فایل، متن، exaggeration، توضیح فارسی)
TEST_LINES = [
    ("neutral_radio", "مرکز، درخواست نیروی کمکی فوری دارم!", 0.45, "بی‌سیم خنثی/رسمی"),
    ("urgent_radio", "مرکز! مظنون از جاده منحرف شده و داره بدون کنترل رانندگی می‌کنه. درخواست نیروی کمکی برای تعقیب دارم!", 0.68, "بی‌سیم فوری/هیجانی"),
    ("calm_conversation", "سلام، امروز هوا خیلی خوبه. یه قهوه می‌خوری؟", 0.40, "مکالمه آرام روزمره"),
    ("angry_shout", "راننده، بزن کنار! همین الان ماشین رو متوقف کن، وگرنه شلیک می‌کنم!", 0.70, "فریاد/خشم"),
    ("happy_commentary", "گل! چه شوتی زد! استادیوم منفجر شد!", 0.65, "هیجان گزارش ورزشی"),
    ("sad_cinematic", "همه‌چیز تموم شد... دیگه هیچ‌وقت به خونه برنمی‌گردیم.", 0.45, "غم سینمایی"),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--ref", default=None,
                    help="فایل مرجع صدای شخصیت (۵-۱۰ ثانیه) برای کلونینگ؛ پیش‌فرض: صدای پیش‌فرض پایه")
    ap.add_argument("--device", default="auto")
    args = ap.parse_args()

    from chatterbox_engine import ChatterboxPersianEngine, audit_environment

    audit = audit_environment(probe_network=not args.dry_run)
    print("== ممیزی محیط ==")
    print(json.dumps(audit, ensure_ascii=False, indent=1))
    print("\nبرنامه تست:")
    for name, text, exag, desc in TEST_LINES:
        print(f"  {name}.wav  exaggeration={exag}  {desc}")
    if args.dry_run:
        print("\nDRY RUN: هیچ وزنی دانلود و هیچ صدایی تولید نشد.")
        return 0

    out_dir = os.path.join(ROOT, "work", "output", "tests", "chatterbox")
    os.makedirs(out_dir, exist_ok=True)
    t0 = time.time()
    eng = ChatterboxPersianEngine(device=args.device)
    eng.load()
    load_s = round(time.time() - t0, 1)
    print(f"مدل بارگذاری شد (دستگاه: {eng.device}، {load_s} ثانیه)")

    import soundfile as sf
    manifest = []
    for name, text, exag, desc in TEST_LINES:
        out = os.path.join(out_dir, name + ".wav")
        t1 = time.time()
        eng.synthesize(text, out, reference_wav=args.ref, exaggeration=exag)
        gen_s = round(time.time() - t1, 1)
        info = sf.info(out)
        x, sr = sf.read(out)
        rms = float((x ** 2).mean() ** 0.5) if len(x) else 0.0
        manifest.append({
            "file": name + ".wav", "desc": desc, "text": text,
            "exaggeration": exag, "reference": args.ref,
            "duration_s": round(info.frames / info.samplerate, 2),
            "sample_rate": info.samplerate, "channels": info.channels,
            "rms": round(rms, 4), "gen_seconds": gen_s,
            "valid": info.samplerate == 24000 and info.frames > 0 and rms > 0.001,
        })
        print(f"OK {name}.wav dur={manifest[-1]['duration_s']}s gen={gen_s}s valid={manifest[-1]['valid']}")
    json.dump({"audit": audit, "load_seconds": load_s, "lines": manifest},
              open(os.path.join(out_dir, "manifest.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(f"\nتمام شد. خروجی: {out_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
