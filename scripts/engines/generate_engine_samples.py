#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
generate_engine_samples.py — تولید نمونه واقعی از هر موتور در دسترس.

روی هر ماشینی (این محیط یا ویندوز شما) اجرا می‌شود: هر موتوری که
وزن/وابستگی‌اش موجود باشد شش خط مرجع را می‌خواند؛ موتور غایب با
دلیل در خروجی رد می‌شود (بدون کرش). در پایان یک فایل مقایسه‌ای
comparison_all.wav (با افکت رادیویی پروژه) و manifest.json ساخته
می‌شود تا کیفیت و تنوع صداها با گوش قضاوت شود.

اجرا:  python scripts/engines/generate_engine_samples.py [out_dir]
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)

from engines import REF_LINES  # noqa: E402

ORDER = [644543, 644509, 527103, 788277, 644563, 644491]


def radio(x, sr, seed):
    try:
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        from build_full_v14 import radio_effect
        return radio_effect(x, sr, seed)
    except Exception:
        return x


def to24k(x, sr):
    import numpy as np
    if sr == 24000:
        return x
    idx = (np.arange(int(round(len(x) * 24000 / sr))) * sr / 24000).astype(int)
    return x[np.minimum(idx, len(x) - 1)]


def build_jobs():
    """فهرست (نام نمایشی, callable(text,out)->wav24k یا None)."""
    import engines

    jobs = []
    gyro = os.path.join(ROOT, "work", "voice_engine", "models",
                        "fa_IR-gyro-medium.onnx")
    if os.path.exists(gyro):
        jobs.append(("piper-gyro (مرد، پشتیبان)",
                     lambda t, o: engines.PiperEngine(gyro).synthesize(t, o)))
    mana = os.path.join(ROOT, "work", "voice_engine", "models",
                        "fa_IR-mana-medium.onnx")
    if os.path.exists(mana):
        jobs.append(("piper-mana (مرد، Mana-TTS)",
                     lambda t, o: engines.PiperEngine(mana).synthesize(t, o)))
    for voice, fa in (("fa-IR-DilaraNeural", "edge-dilara (زن واقعی)"),
                      ("fa-IR-FaridNeural", "edge-farid (مرد واقعی)")):
        jobs.append((fa, (lambda v: lambda t, o: engines.EdgeEngine(v).synthesize(t, o))(voice)))

    def omni_design(instr):
        def run(t, o):
            engines.OmniVoiceEngine().synthesize_design(t, o, instr)
        return run

    for instr, fa in (("male, young adult", "omnivoice-design مرد جوان"),
                      ("male, elderly", "omnivoice-design مرد مسن"),
                      ("female, young adult", "omnivoice-design زن جوان"),
                      ("female, elderly", "omnivoice-design زن مسن")):
        jobs.append((fa, omni_design(instr)))
    return jobs


def main():
    import numpy as np
    import soundfile as sf

    out_dir = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        ROOT, "work", "output", "tests", "engines", "all")
    os.makedirs(out_dir, exist_ok=True)
    manifest = []
    montage = []

    for name, fn in build_jobs():
        slug = name.split()[0].replace("-", "_")
        sub = os.path.join(out_dir, slug)
        os.makedirs(sub, exist_ok=True)
        ok, err =True, ""
        for tid in ORDER:
            out = os.path.join(sub, f"line_{tid}.wav")
            try:
                fn(REF_LINES[tid], out)
                x, sr = sf.read(out)
                if x.ndim > 1:
                    x = x[:, 0]
                x = to24k(x.astype(np.float32), sr)
                x = x / (np.max(np.abs(x)) or 1.0) * 0.85
                x = radio(x, 24000, tid)
                sf.write(out, x, 24000)
                montage.append(np.zeros(24000, dtype=np.float32))
                montage.append(x)
            except Exception as e:  # موتور غایب/مسدود: رد با دلیل
                ok, err = False, f"{type(e).__name__}: {e}"
                break
        manifest.append({"engine": name, "ok": ok, "error": err})
        print(("OK  " if ok else "SKIP") + f" {name} {err}")

    # نمونه رسمی هانییه (زن واقعی، CC-0) اگر موجود باشد به انتها اضافه می‌شود
    haaniye = os.path.join(ROOT, "work", "voice_engine", "samples",
                           "haaniye_official_sample.wav")
    if os.path.exists(haaniye):
        x, sr = sf.read(haaniye)
        if x.ndim > 1:
            x = x[:, 0]
        x = to24k(x.astype(np.float32), sr)
        montage.append(np.zeros(24000, dtype=np.float32))
        montage.append(x / (np.max(np.abs(x)) or 1.0) * 0.85)
        manifest.append({"engine": "haaniye نمونه رسمی (زن واقعی)",
                         "ok": True, "error": ""})

    if montage:
        sf.write(os.path.join(out_dir, "comparison_all.wav"),
                 np.concatenate(montage), 24000)
    json.dump(manifest, open(os.path.join(out_dir, "manifest.json"), "w",
                             encoding="utf-8"), ensure_ascii=False, indent=1)
    print("پایان. پوشه:", out_dir)


if __name__ == "__main__":
    main()
