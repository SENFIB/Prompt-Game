#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
generate_parsvoice_samples.py — تولید نمونه‌های احساسی فارسی با ParsVoice-XTTS
(مدل جایگزین Chatterbox). همان ۶ خط آزمایشگاه احساسی + خط پل، با رفرنس‌های
دوبلورهای واقعی (از مخزن HF) و متن دقیق رفرنس برای کلونینگ XTTS.
خطایابی: مانیفست به‌صورت افزایشی نوشته می‌شود و خطای هر خط جداگانه ثبت می‌گردد
تا حتی در خرابی جزئی، فایل‌های موفق روی برنچ نتایج کامیت شوند.
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)

# (کلید، متن، فایل رفرنس، احساس، جنسیت رفرنس)
LINES = [
    ("anger_male", "تو دروغ گفتی! همه‌چیز رو بهم ریختی، دیگه حرفی با تو ندارم!",
     "samples/04_yakideh_drama.wav", "anger_rage", "male"),
    ("fear_female", "نه... نه، لطفاً! اون داره میاد، باید فرار کنیم، همین الان!",
     "samples/05_shokoofandeh_expressive.wav", "fear_panic", "female"),
    ("urgency_male_radio", "مرکز، مرکز! مظنون مسلحه، همه عقب بکشید! عقب بکشید!",
     "samples/03_medghalchi_epic.wav", "urgency_tension", "male"),
    ("sadness_female", "من دیگه چیزی برای از دست دادن ندارم... همه‌چیز تموم شده...",
     "samples/01_mana_cinema.wav", "sadness_grief", "female"),
    ("excitement_male", "باورم نمیشه! انجامش دادیم! ما بردیم، بالاخره بردیم!",
     "samples/04_yakideh_drama.wav", "happiness_excitement", "male"),
    ("surprise_female", "چی؟! تو اینجا چی کار می‌کنی؟! این امکان نداره!",
     "samples/05_shokoofandeh_expressive.wav", "surprise_shock", "female"),
    ("bridge_urgent_male", "صبر کن! صدای تیراندازی از سمت پل میاد! همه عقب برن، همین الان!",
     "samples/03_medghalchi_epic.wav", "urgency_tension", "male"),
]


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


def main():
    from parsvoice_engine import ParsVoiceEngine, HF_REPO, REF_REPO
    from huggingface_hub import hf_hub_download
    import soundfile as sf
    import numpy as np

    out_dir = os.path.join(ROOT, "work", "output", "tests", "parsvoice")
    os.makedirs(out_dir, exist_ok=True)
    manifest_path = os.path.join(out_dir, "parsvoice_manifest.json")

    # متن دقیق رفرنس‌ها (برای شرطی‌سازی XTTS لازم نیست، ولی برای سند و اطمینان ذخیره می‌شود)
    sm_path = os.path.join(ROOT, "models/chatterbox_persian_expressive/samples/samples_manifest.json")
    ref_texts = {}
    if os.path.exists(sm_path):
        for s in json.load(open(sm_path, encoding="utf-8")):
            ref_texts[s["file"]] = " ".join(str(s.get("text", "")).split())

    refs = {}
    for _, _, rf, _, _ in LINES:
        if rf not in refs:
            refs[rf] = hf_hub_download(repo_id=REF_REPO, filename=rf)
            print("ref ready:", rf, "text:", ref_texts.get(rf, "")[:60], flush=True)

    eng = ParsVoiceEngine()
    t0 = time.time()
    try:
        eng.load()
    except Exception as e:
        import traceback
        traceback.print_exc()
        json.dump({"fatal_error": repr(e), "hf_repo": HF_REPO},
                  open(manifest_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("FATAL load:", e, flush=True)
        return 1
    load_s = round(time.time() - t0, 1)
    print(f"model loaded mode={eng.mode} in {load_s}s", flush=True)
    try:
        import torch
        torch_ver = torch.__version__
        cuda = bool(torch.cuda.is_available())
    except Exception:
        torch_ver, cuda = "?", False

    manifest = []
    for key, text, rf, emotion, gender in LINES:
        out = os.path.join(out_dir, f"{key}.wav")
        t1 = time.time()
        try:
            eng.synthesize(text, out, reference_wav=refs[rf])
            gen_s = round(time.time() - t1, 1)
            info = sf.info(out)
            x, sr = sf.read(out)
            if x.ndim > 1:
                x = x[:, 0]
            rms = float((x ** 2).mean() ** 0.5) if len(x) else 0.0
            entry = {"line": key, "text": text, "emotion": emotion, "ref_gender": gender,
                     "reference_file": rf, "reference_text": ref_texts.get(rf, ""),
                     "engine": HF_REPO, "load_mode": eng.mode,
                     "duration_s": round(info.frames / info.samplerate, 2),
                     "sample_rate": info.samplerate, "channels": info.channels,
                     "rms": round(rms, 4),
                     "peak": round(float(np.max(np.abs(x))), 3) if len(x) else 0.0,
                     "f0_median_hz": median_f0(x.astype("float32"), sr),
                     "gen_seconds": gen_s,
                     "valid": info.frames > 0 and rms > 0.001}
            print(f"OK {key} dur={entry['duration_s']}s gen={gen_s}s valid={entry['valid']}", flush=True)
        except Exception as e:
            import traceback
            traceback.print_exc()
            entry = {"line": key, "text": text, "emotion": emotion, "ref_gender": gender,
                     "reference_file": rf, "error": repr(e), "valid": False}
            print(f"FAILED {key}: {e!r}", flush=True)
        manifest.append(entry)
        json.dump({"lines": manifest, "load_seconds": load_s, "load_mode": eng.mode,
                   "torch": torch_ver, "cuda_available": cuda, "hf_repo": HF_REPO},
                  open(manifest_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    ok = sum(1 for e in manifest if e.get("valid"))
    print(f"done: {ok}/{len(manifest)} valid")
    return 0 if ok >= 1 else 1


if __name__ == "__main__":
    sys.exit(main())
