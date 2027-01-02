#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
generate_dub_lines.py — تولید دیالوگ‌های فارسی با موتور واقعی Chatterbox Persian
Expressive روی فیلم‌نامه dub_script.json (کارگردانی احساس هر خط + شخصیت ثابت).

اجرا (در GitHub Actions رایگان یا هر محیط دارای torch):
  python generate_dub_lines.py --verify-set     # فقط ۱۲ خط نماینده همه احساس‌ها/صداها
  python generate_dub_lines.py --limit 224      # تولید کامل
خروجی: work/output/dubbing/lines/<wave_id>.wav + dub_manifest.json
رفرنس‌های بلند (>12s) به ۱۰ ثانیه اول بریده می‌شوند (سازگار با کلونینگ صفر-شات).
پس‌پردازش: خطوط رادیویی = باند رادیویی + نویز استاتیک ملایم؛ نجوا = کاهش گین.
"""
import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "scripts", "engines"))


def median_f0(x, sr):
    import numpy as np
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


def _lowpass(x, alpha):
    import numpy as np
    y = np.empty_like(x)
    acc = 0.0
    for i, v in enumerate(x):
        acc += alpha * (v - acc)
        y[i] = acc
    return y


def radio_post(x, sr, rng):
    """باند صوتی رادیو (تقریبی) + استاتیک ملایم زیر صدا."""
    import numpy as np
    # bandpass تقریبی: highpass(حذف مؤلفه کند) روی lowpass
    y = _lowpass(x, 0.18)
    y = y - _lowpass(y, 0.004)
    y = y / (np.max(np.abs(y)) + 1e-9) * 0.89
    static = rng.normal(0, 0.012, len(y)).astype("float32")
    decay = np.linspace(1.0, 0.4, len(y), dtype="float32")
    return (y + static * decay).astype("float32")


def trim_ref(path, max_s=10.0, sr=24000):
    import soundfile as sf
    x, s = sf.read(path)
    if len(x) / s > max_s:
        cut = path[:-4] + f"_trim{int(max_s)}s.wav"
        sf.write(cut, x[: int(max_s * s)], s)
        return cut
    return path


def select_verify(lines, max_n=12):
    seen, picked = set(), []
    for l in lines:
        key = (l["emotion"], l["gender"])
        if l["emotion"] not in seen:
            picked.append(l)
            seen.add(l["emotion"])
    # تکمیل با جنسیت مخالف برای احساس‌های پرتکرار
    for l in lines:
        if len(picked) >= max_n:
            break
        if l not in picked and (l["emotion"], l["gender"]) not in \
                {(p["emotion"], p["gender"]) for p in picked}:
            picked.append(l)
    return picked[:max_n]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--verify-set", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--out-dir", default=os.path.join(ROOT, "work/output/dubbing/lines"))
    args = ap.parse_args()

    script = json.load(open(os.path.join(HERE, "dub_script.json"), encoding="utf-8"))
    if args.verify_set:
        script = select_verify(script)
        print(f"verify set: {len(script)} lines")
    elif args.limit:
        script = script[: args.limit]

    from chatterbox_engine import ChatterboxPersianEngine, HF_REPO, audit_environment
    from huggingface_hub import hf_hub_download
    import soundfile as sf
    import numpy as np

    os.makedirs(args.out_dir, exist_ok=True)
    refs = {}
    for l in script:
        rf = l["reference_file"]
        if rf not in refs:
            refs[rf] = trim_ref(hf_hub_download(repo_id=HF_REPO, filename=rf))
            print("ref ready:", rf, "->", refs[rf])

    eng = ChatterboxPersianEngine()
    t0 = time.time()
    eng.load()
    load_s = round(time.time() - t0, 1)
    print(f"model loaded device={eng.device} in {load_s}s")

    rng = np.random.default_rng(7)
    manifest = []
    for i, l in enumerate(script):
        out = os.path.join(args.out_dir, f"{l['wave_id']}.wav")
        st = dict(l["settings"])
        st.pop("note_fa", None); st.pop("scores_top", None)
        t1 = time.time()
        eng.synthesize(l["fa"], out, reference_wav=refs[l["reference_file"]], **st)
        gen_s = round(time.time() - t1, 1)
        x, sr = sf.read(out)
        if x.ndim > 1:
            x = x[:, 0]
        x = x.astype("float32")
        if l["is_radio"]:
            x = radio_post(x, sr, rng)
        elif l["emotion"] == "whisper_quiet":
            x = x * 0.5
        else:
            peak = np.max(np.abs(x)) + 1e-9
            if peak > 0.89:
                x = x * (0.89 / peak)
        sf.write(out, x, sr, subtype="PCM_16")
        dur = round(len(x) / sr, 2)
        rms = float((x ** 2).mean() ** 0.5) if len(x) else 0.0
        entry = {
            "wave_id": l["wave_id"], "text_id": l["text_id"],
            "en": l["en"], "fa": l["fa"], "gender": l["gender"],
            "character": l["character"], "reference_file": l["reference_file"],
            "emotion": l["emotion"], "is_radio": l["is_radio"],
            "settings": {k: l["settings"][k] for k in
                         ("exaggeration", "temperature", "cfg_weight")},
            "target_duration_s": l["target_duration_s"],
            "duration_s": dur,
            "duration_ratio": round(dur / l["target_duration_s"], 2) if l["target_duration_s"] else None,
            "sample_rate": sr, "rms": round(rms, 4),
            "f0_median_hz": median_f0(x, sr),
            "gen_seconds": gen_s,
            "valid": sr == 24000 and len(x) > 0 and rms > 0.001,
        }
        manifest.append(entry)
        print(f"[{i+1}/{len(script)}] wave {l['wave_id']} {l['emotion']} "
              f"dur={dur}s (ratio {entry['duration_ratio']}) gen={gen_s}s valid={entry['valid']}")
        json.dump(manifest, open(os.path.join(args.out_dir, "dub_manifest.json"), "w",
                                 encoding="utf-8"), ensure_ascii=False, indent=1)

    meta = {"audit": audit_environment(probe_network=False), "load_seconds": load_s,
            "device": eng.device, "mode": "verify" if args.verify_set else "full",
            "total_lines": len(manifest), "valid_lines": sum(e["valid"] for e in manifest)}
    json.dump(meta, open(os.path.join(args.out_dir, "dub_run_meta.json"), "w",
                         encoding="utf-8"), ensure_ascii=False, indent=1)
    print("DONE", meta)
    return 0 if meta["valid_lines"] == len(manifest) else 2


if __name__ == "__main__":
    sys.exit(main())
