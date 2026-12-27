#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
run_evc_stage2.py — مرحله ۲: تبدیل احساس با Seed-VC v2 (Plachtaa/seed-vc).

برای هر تبدیل: منبع = WAV خنثی Chatterbox (مرحله ۱)؛ رفرنس سبک = رفرنس احساسی
همان دوبلور؛ --convert-style True؛ هویت گوینده از منبع حفظ می‌شود
(similarity-cfg-rate) و وضوح گفتار با intelligibility-cfg-rate کنترل می‌شود.
این اسکریپت با venv جدا (seed-vc) اجرا می‌شود و inference_v2.py را زیرپروセスی صدا می‌زند.
مانیفست افزایشی: اگر یک تبدیل فروپاشید بقیه ادامه می‌یابند و خطا ثبت می‌شود.
"""
import argparse
import json
import os
import subprocess
import sys
import time

CONVERSIONS = [
    # (منبع، احساس، فایل رفرنس سبک، length_adjust)
    ("male", "anger", "ref_anger_male.wav", 0.92),
    ("male", "extreme_anger", "ref_extreme_anger_male.wav", 0.85),
    ("male", "happiness", "ref_happiness_male.wav", 0.95),
    ("male", "excitement", "ref_excitement_male.wav", 0.90),
    ("male", "fear", "ref_fear_male.wav", 1.00),
    ("male", "anxiety", "ref_anxiety_male.wav", 0.90),
    ("male", "sadness", "ref_sadness_male.wav", 1.15),
    ("male", "surprise", "ref_surprise_male.wav", 1.00),
    ("male", "confidence", "ref_confidence_male.wav", 1.00),
    ("male", "urgent_aggressive", "ref_urgent_aggressive_male.wav", 0.90),
    ("female", "anger", "ref_anger_female.wav", 0.92),
    ("female", "happiness", "ref_happiness_female.wav", 0.95),
    ("female", "fear", "ref_fear_female.wav", 1.00),
    ("female", "sadness", "ref_sadness_female.wav", 1.15),
]
DIFFUSION_STEPS = 25
INTELL_CFG = 0.7
SIM_CFG = 0.7


def median_f0(x, sr):
    import numpy as np
    if len(x) < int(sr * 0.05):
        return None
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


def stats(path):
    import soundfile as sf
    import numpy as np
    info = sf.info(path)
    x, sr = sf.read(path)
    if x.ndim > 1:
        x = x[:, 0]
    rms = float((x ** 2).mean() ** 0.5) if len(x) else 0.0
    return {"duration_s": round(info.frames / info.samplerate, 2), "sample_rate": info.samplerate,
            "channels": info.channels, "rms": round(rms, 4),
            "peak": round(float(np.max(np.abs(x))), 3) if len(x) else 0.0,
            "f0_median_hz": median_f0(x.astype("float32"), sr),
            "valid": info.frames > 0 and rms > 0.001}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seedvc-dir", required=True)
    ap.add_argument("--stage1-dir", required=True)
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args()

    os.makedirs(args.out_dir, exist_ok=True)
    script = os.path.join(args.seedvc_dir, "inference_v2.py")
    manifest = []
    mpath = os.path.join(args.out_dir, "stage2_manifest.json")

    def dump():
        json.dump({"conversions": manifest,
                   "settings": {"model": "Seed-VC v2 (Plachtaa/seed-vc)",
                                "diffusion_steps": DIFFUSION_STEPS,
                                "intelligibility_cfg_rate": INTELL_CFG,
                                "similarity_cfg_rate": SIM_CFG, "convert_style": True}},
                  open(mpath, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for gender, emotion, ref_fn, ladj in CONVERSIONS:
        src = os.path.abspath(os.path.join(args.stage1_dir, f"source_neutral_{gender}.wav"))
        ref = os.path.abspath(os.path.join(args.stage1_dir, ref_fn))
        if not os.path.exists(ref):
            alt = ref[:-4] + "_t10.wav"
            if os.path.exists(alt):
                ref = alt
        out_name = f"{gender}_{emotion}.wav"
        out_wav = os.path.join(args.out_dir, out_name)
        tmp_out = os.path.abspath(os.path.join(args.out_dir, f"_tmp_{gender}_{emotion}"))
        os.makedirs(tmp_out, exist_ok=True)
        cmd = [sys.executable, script,
               "--source", src, "--target", ref, "--output", tmp_out,
               "--diffusion-steps", str(DIFFUSION_STEPS),
               "--length-adjust", f"{ladj:.2f}",
               "--intelligibility-cfg-rate", str(INTELL_CFG),
               "--similarity-cfg-rate", str(SIM_CFG),
               "--convert-style", "True"]
        t1 = time.time()
        entry = {"file": out_name, "gender": gender, "emotion": emotion,
                 "source_file": os.path.basename(src), "style_ref_file": ref_fn,
                 "length_adjust": ladj}
        try:
            r = subprocess.run(cmd, cwd=args.seedvc_dir, capture_output=True,
                               text=True, timeout=2700)
            entry["gen_seconds"] = round(time.time() - t1, 1)
            entry["returncode"] = r.returncode
            if r.returncode != 0:
                entry["error"] = (r.stderr or r.stdout)[-1500:]
                entry["valid"] = False
            else:
                wavs = sorted(f for f in os.listdir(tmp_out) if f.endswith(".wav"))
                if not wavs:
                    entry["error"] = "Seed-VC produced no wav"
                    entry["valid"] = False
                else:
                    import shutil
                    shutil.copy(os.path.join(tmp_out, wavs[0]), out_wav)
                    entry.update(stats(out_wav))
        except Exception as e:
            entry["error"] = repr(e)
            entry["valid"] = False
            entry["gen_seconds"] = round(time.time() - t1, 1)
        manifest.append(entry)
        print(f"{gender}/{emotion}: valid={entry.get('valid')} "
              f"dur={entry.get('duration_s')} gen={entry.get('gen_seconds')}s "
              f"{str(entry.get('error',''))[:120]}", flush=True)
        dump()

    ok = sum(1 for e in manifest if e.get("valid"))
    print(f"stage2 done: {ok}/{len(manifest)} valid")
    return 0 if ok >= 1 else 1


if __name__ == "__main__":
    sys.exit(main())
