#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
generate_single_chatterbox_sample.py — تولید فقط یک نمونه صوتی درخواستی.

متن: «صبر کن! صدای تیراندازی از سمت پل میاد! همه عقب برن، همین الان!»
لحن: مردانه، مضطرب و فوری (رفرنس مردانه مدقالچی از مخزن HF + exaggeration=0.68).
موتور: Chatterbox Persian Expressive واقعی (چک‌پوینت فارسی از HF، کش فقط در رانر).
خروجی: WAV با نرخ نمونه اصلی موتور (24000 Hz) + manifest.json با متن و تنظیمات.
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)

TEXT = "صبر کن! صدای تیراندازی از سمت پل میاد! همه عقب برن، همین الان!"
REF_FILE = "samples/03_medghalchi_epic.wav"   # رفرنس مردانه (مدقالچی، حماسی)
SETTINGS = dict(exaggeration=0.68, cfg_weight=0.50, temperature=0.60,
                repetition_penalty=1.6, min_p=0.05, seed=42)
OUT_NAME = "urgent_male_shooting_bridge.wav"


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
    from chatterbox_engine import ChatterboxPersianEngine, HF_REPO, audit_environment
    from huggingface_hub import hf_hub_download
    import soundfile as sf
    import numpy as np

    out_dir = os.path.join(ROOT, "work", "output", "tests", "chatterbox", "single")
    os.makedirs(out_dir, exist_ok=True)

    ref = hf_hub_download(repo_id=HF_REPO, filename=REF_FILE)
    print("reference (male):", ref)

    eng = ChatterboxPersianEngine()
    t0 = time.time()
    eng.load()
    load_s = round(time.time() - t0, 1)
    print(f"model loaded device={eng.device} in {load_s}s")

    out = os.path.join(out_dir, OUT_NAME)
    t1 = time.time()
    eng.synthesize(TEXT, out, reference_wav=ref, **SETTINGS)
    gen_s = round(time.time() - t1, 1)

    info = sf.info(out)
    x, sr = sf.read(out)
    if x.ndim > 1:
        x = x[:, 0]
    rms = float((x ** 2).mean() ** 0.5) if len(x) else 0.0
    entry = {
        "file": OUT_NAME,
        "text": TEXT,
        "tone": "male, anxious and urgent (male reference + exaggeration 0.68)",
        "engine": "Chatterbox Persian Expressive (real fa checkpoint from HF)",
        "hf_repo": HF_REPO,
        "reference_file": REF_FILE,
        "settings": SETTINGS,
        "language_id": None,
        "sample_rate": info.samplerate,
        "channels": info.channels,
        "duration_s": round(info.frames / info.samplerate, 2),
        "frames": int(info.frames),
        "rms": round(rms, 4),
        "peak": round(float(np.max(np.abs(x))), 4) if len(x) else 0.0,
        "f0_median_hz": median_f0(out),
        "load_seconds": load_s,
        "gen_seconds": gen_s,
        "device": eng.device,
        "audit": audit_environment(probe_network=False),
        "valid": info.samplerate == 24000 and info.frames > 0 and rms > 0.001,
    }
    json.dump(entry, open(os.path.join(out_dir, "single_manifest.json"), "w",
                          encoding="utf-8"), ensure_ascii=False, indent=1)
    print("OK", entry)
    if not entry["valid"]:
        print("INVALID OUTPUT", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
