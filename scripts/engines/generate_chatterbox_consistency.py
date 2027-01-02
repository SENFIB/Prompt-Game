#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
generate_chatterbox_consistency.py — تست رفرنس‌محور صداهای مرد/زن و ثبات هویت.

دو رفرنس واقعی از خود مخزن HF گرفته می‌شود (نمونه‌های دوبلور سازنده):
  مرد:  samples/03_medghalchi_epic.wav        (نصرالله مدقالچی، حماسی)
  زن:   samples/05_shokoofandeh_expressive.wav (زهره شکوفنده، محاوره‌ای/هیجانی)
برای هر رفرنس دو خط متفاوت تولید و F0 میانه اندازه‌گیری می‌شود:
  - تفاوت F0 مرد/زن = شواهد عینی «هویت صوتی متمایز»
  - نزدیکی F0 دو خط یک رفرنس = شواهد ثبات هویت همان شخصیت
ادعای «صدای بومی مرد/زن» نمی‌شود؛ فقط کلونینگ صفر-شات از رفرنس واقعی تست می‌شود.
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)

REFS = {
    "male": "samples/03_medghalchi_epic.wav",
    "female": "samples/05_shokoofandeh_expressive.wav",
}
LINES = [
    ("line1_radio", "مرکز، درخواست نیروی کمکی فوری دارم!"),
    ("line2_calm", "سلام، امروز هوا خیلی خوبه. یه قهوه می‌خوری؟"),
]
LINE_TIMEOUT_S = 1200


def median_f0(path):
    import wave as wavmod
    import numpy as np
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


def main():
    from chatterbox_engine import ChatterboxPersianEngine, HF_REPO
    from huggingface_hub import hf_hub_download
    import soundfile as sf

    out_dir = os.path.join(ROOT, "work", "output", "tests", "chatterbox", "consistency")
    os.makedirs(out_dir, exist_ok=True)
    ref_paths = {}
    for g, fn in REFS.items():
        ref_paths[g] = hf_hub_download(repo_id=HF_REPO, filename=fn)
        print("ref", g, "=", ref_paths[g])

    eng = ChatterboxPersianEngine()
    t0 = time.time()
    eng.load()
    print(f"model loaded device={eng.device} in {round(time.time()-t0,1)}s")

    manifest = []
    for g, ref in ref_paths.items():
        for lname, text in LINES:
            out = os.path.join(out_dir, f"{g}_{lname}.wav")
            t1 = time.time()
            eng.synthesize(text, out, reference_wav=ref, exaggeration=0.55)
            gen_s = round(time.time() - t1, 1)
            info = sf.info(out)
            x, sr = sf.read(out)
            rms = float((x ** 2).mean() ** 0.5) if len(x) else 0.0
            entry = {"file": f"consistency/{g}_{lname}.wav", "ref_gender": g,
                     "ref_file": REFS[g], "text": text, "gen_seconds": gen_s,
                     "duration_s": round(info.frames / info.samplerate, 2),
                     "sample_rate": info.samplerate,
                     "f0_median": median_f0(out), "rms": round(rms, 4),
                     "valid": info.samplerate == 24000 and info.frames > 0 and rms > 0.001}
            manifest.append(entry)
            print("OK", entry["file"], "F0=", entry["f0_median"], "gen=", gen_s, "s")
    json.dump(manifest, open(os.path.join(out_dir, "consistency_manifest.json"), "w",
                             encoding="utf-8"), ensure_ascii=False, indent=1)
    print("done:", out_dir)
    return 0


if __name__ == "__main__":
    sys.exit(main())
