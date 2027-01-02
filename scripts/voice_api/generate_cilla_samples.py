#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
generate_cilla_samples.py — تست مقایسه‌ای واقعی Cilla v2.

ماتریس تست:
  الف) هر ۶ صدای فارسی با یک خط خنثی (هویت/جنس/سن صدا)
  ب) احساسات angry / happy / sad روی یک صدای زن (parisa) و یک صدای مرد (milad)
  ج) مکث [pause] + اندازه‌گیری واقعی طول سکوت در خروجی
  د) بی‌سیم فوری پلیس (644543) با تگ angry و مکث بین جمله‌ها
  هـ) کاوش ترس/اضطراب با sad کم‌شدت (تگ ترس بومی در Cilla نیست — صادقانه برچسب خورده)
  و) ثبات هویت: دو خط متفاوت با یک صدا و مقایسه زیربمی (F0)

اجرا:
  python scripts\\voice_api\\generate_cilla_samples.py --dry-run   (بدون کلید و شبکه؛ فقط برنامه)
  python scripts\\voice_api\\generate_cilla_samples.py             (نیازمند CILLA_API_KEY)

خروجی: work\\output\\tests\\cilla\\{voices,emotions}\\*.wav + comparison_cilla.wav + manifest.json
هزینه تخمینی در dry-run چاپ می‌شود؛ قبل از سنتز واقعی مانده کردیت از /v1/usage چک می‌شود.
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)

from base import SynthJob  # noqa: E402
from cilla import VOICES, CillaAdapter, estimate_credits  # noqa: E402

NEUTRAL = "مرکز، درخواست نیروی کمکی فوری دارم!"
CONSISTENCY_2 = "مظنون از جاده خارج شد! تکرار می‌کنم، از جاده خارج شده و وارد مسیر خارج از جاده شده!"

PLAN = []  # (گروه, نام فایل, job kwargs, توضیح فارسی)


def _add(group, fname, text, voice, desc, **kw):
    PLAN.append((group, fname, dict(text=text, voice_id=voice, **kw), desc))


def build_plan(voices=None):
    PLAN.clear()
    for vid in (voices or list(VOICES)):
        g = VOICES[vid]["gender"]
        _add("voices", f"{vid}_neutral", NEUTRAL, vid,
             f"صدای {VOICES[vid]['name_fa']} ({'زن' if g == 'female' else 'مرد'}) — خنثی")
    for vid in ("parisa", "milad"):
        if voices and vid not in voices:
            continue
        _add("emotions", f"{vid}_angry",
             "راننده، بزن کنار! همین الان ماشین رو متوقف کن، وگرنه شلیک می‌کنم!",
             vid, "خشم/فریاد", emotion="angry", intensity=1.0)
        _add("emotions", f"{vid}_happy_commentary",
             "گل! چه شوتی زد! استادیوم منفجر شد!",
             vid, "شادی/هیجان گزارش ورزشی", emotion="happy", intensity=1.0)
        _add("emotions", f"{vid}_sad_cinematic",
             "همه‌چیز تموم شد. دیگه هیچ‌وقت به خونه برنمی‌گردیم.",
             vid, "غم سینمایی + مکث یک‌ثانیه‌ای", segments=[
                 ("sad", 0.85, "همه‌چیز تموم شد."), ("pause", 0.9),
                 ("sad", 0.85, "دیگه هیچ‌وقت به خونه برنمی‌گردیم.")])
        _add("emotions", f"{vid}_radio_urgent",
             "مرکز! مظنون از جاده منحرف شده و داره بدون کنترل رانندگی می‌کنه. درخواست نیروی کمکی برای تعقیب دارم!",
             vid, "بی‌سیم فوری پلیس", segments=[
                 ("angry", 0.9, "مرکز! مظنون از جاده منحرف شده"), ("pause", 0.3),
                 ("angry", 0.9, "و داره بدون کنترل رانندگی می‌کنه!"), ("pause", 0.3),
                 (None, 0, "درخواست نیروی کمکی برای تعقیب دارم!")])
        _add("emotions", f"{vid}_fear_probe",
             "نمی‌دونم... صداهای پا نزدیک‌تر می‌شه... باید فرار کنیم!",
             vid, "کاوش ترس با sad (تگ ترس بومی نیست)", segments=[
                 ("sad", 0.65, "نمی‌دونم... صداهای پا نزدیک‌تر می‌شه..."),
                 ("pause", 0.5), ("sad", 0.8, "باید فرار کنیم!")])
    _add("voices", "parisa_consistency2", CONSISTENCY_2, "parisa",
         "ثبات هویت پریسا (خط دوم)")
    _add("voices", "milad_consistency2", CONSISTENCY_2, "milad",
         "ثبات هویت میلاد (خط دوم)")
    return PLAN


def median_f0(path):
    import numpy as np
    import wave as wavmod
    w = wavmod.open(path)
    sr, n = w.getframerate(), w.getnframes()
    x = np.frombuffer(w.readframes(n), dtype=np.int16).astype(np.float32) / 32768
    w.close()
    frame, hop, out = int(sr * 0.04), int(sr * 0.01), []
    for s in range(0, len(x) - frame, hop):
        seg = x[s:s + frame]
        if np.sqrt(np.mean(seg ** 2)) < 0.02:
            continue
        seg = seg - seg.mean()
        ac = np.correlate(seg, seg, "full")[len(seg) - 1:]
        lo, hi = int(sr / 400), int(sr / 60)
        if hi >= len(ac):
            continue
        pk = lo + int(np.argmax(ac[lo:hi]))
        if ac[0] > 0 and ac[pk] / ac[0] > 0.45:
            out.append(sr / pk)
    return round(float(np.median(out)), 1) if out else None


def longest_silence(path, thresh=0.02):
    import numpy as np
    import soundfile as sf
    x, sr = sf.read(path)
    if x.ndim > 1:
        x = x[:, 0]
    silent = np.abs(x) < thresh
    best = cur = 0
    for s in silent:
        cur = cur + 1 if s else 0
        best = max(best, cur)
    return round(best / sr, 2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true",
                    help="بدون کلید/شبکه: فقط برنامه تست و برآورد کردیت")
    ap.add_argument("--model", default="cilla-lite",
                    choices=("cilla-lite", "cilla-mini"))
    ap.add_argument("--voices", default=None,
                    help="مثلاً parisa,milad (پیش‌فرض: هر ۶ صدا)")
    args = ap.parse_args()

    voices = args.voices.split(",") if args.voices else None
    plan = build_plan(voices)
    total_chars = sum(len(kw["text"]) for _, _, kw, _ in plan)
    est = estimate_credits(total_chars, args.model)
    print(f"برنامه تست: {len(plan)} فایل | حروف: {total_chars} | "
          f"کردیت تخمینی ({args.model}): {est}")
    for group, fname, kw, desc in plan:
        print(f"  [{group}] {fname}.wav — {desc}")

    if args.dry_run:
        print("\nDRY RUN: هیچ درخواستی ارسال نشد.")
        return 0

    if not os.environ.get("CILLA_API_KEY"):
        print("\nخطا: CILLA_API_KEY تنظیم نشده است.")
        print("۱) ثبت‌نام رایگان: https://app.oncillaai.com")
        print("۲) ساخت کلید: https://app.oncillaai.com/keys")
        print("۳) ویندوز (PowerShell):  $env:CILLA_API_KEY = \"cilla_...\"")
        print("   یا دائمی: setx CILLA_API_KEY \"cilla_...\" (بعد ترمینال را ببندید و باز کنید)")
        return 2

    adapter = CillaAdapter(args.model)
    usage = adapter.usage()
    print("پلن حساب:", json.dumps(usage.get("plan", {}), ensure_ascii=False),
          "| مانده کردیت:", usage.get("credits", {}).get("remaining"))
    remaining = usage.get("credits", {}).get("remaining", 0)
    if est > remaining:
        print(f"هشدار: تست {est} کردیت می‌خواهد ولی مانده {remaining} است؛ "
              "با --model cilla-mini یا صداهای کمتر دوباره اجرا کنید.")
        return 3

    out_root = os.path.join(ROOT, "work", "output", "tests", "cilla")
    manifest = []
    montage_parts = []
    import numpy as np
    import soundfile as sf
    for group, fname, kw, desc in plan:
        sub = os.path.join(out_root, group)
        os.makedirs(sub, exist_ok=True)
        out = os.path.join(sub, fname + ".wav")
        job = SynthJob(model=args.model, **kw)
        res = adapter.synthesize(job, out_path=out)
        f0 = median_f0(out)
        sil = longest_silence(out) if "sad_cinematic" in fname or "pause" in fname else None
        manifest.append({"file": f"{group}/{fname}.wav", "desc": desc,
                         "voice": kw["voice_id"], "cached": res.cached,
                         "credits": res.credits, "f0_median": f0,
                         "longest_silence_s": sil, "request_id": res.request_id})
        print(f"OK {fname}.wav  F0={f0}Hz credits={res.credits} cached={res.cached}")
        x, sr = sf.read(out)
        if x.ndim > 1:
            x = x[:, 0]
        montage_parts.append(np.zeros(int(0.7 * sr), dtype=np.float32))
        montage_parts.append(x.astype(np.float32))

    if montage_parts:
        sf.write(os.path.join(out_root, "comparison_cilla.wav"),
                 np.concatenate(montage_parts), 24000)
    json.dump(manifest, open(os.path.join(out_root, "manifest.json"), "w",
                             encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"\nتمام شد. پوشه خروجی: {out_root}")
    print("فایل مقایسه را گوش کنید و manifest.json را برای بررسی کیفیت برگردانید.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
