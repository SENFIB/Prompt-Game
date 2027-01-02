#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
generate_evc_stage1.py — مرحله ۱ خط لوله دو-مرحله‌ای EVC.

صدای خنثی اصلی با موتور موجود Chatterbox Persian Expressive ساخته می‌شود
(بدون تغییر معماری)، به‌همراه رفرنس‌های احساسی «اجراشده» از همان رفرنسِ
همان دوبلور (برای انتقال سبک در Seed-VC). خروجی در stage1/ :
  source_neutral_male.wav / source_neutral_female.wav  (ورودی تبدیل)
  ref_<emotion>_male.wav / ref_<emotion>_female.wav    (رفرنس سبک/احساس)
اجرای مرحله ۲ (Seed-VC) با اسکریپت run_evc_stage2.py و venv جدا انجام می‌شود
(ناسازگاری نسخه transformers بین chatterbox-tts و seed-vc).
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)

MED = "samples/03_medghalchi_epic.wav"        # مرد حماسی/اقتدار
SHO = "samples/05_shokoofandeh_expressive.wav"  # زن بیانی

# (کلید تبدیل، متن رفرنس احساسی، exaggeration، temperature، cfg، length_adjust مرحله۲)
MALE_REFS = [
    ("anger", "تو دروغ گفتی! همه‌چیز رو بهم ریختی، دیگه حرفی با تو ندارم!", 0.85, 0.75, 0.65, 0.92),
    ("extreme_anger", "تو دروغ گفتی! همه‌چیز رو بهم ریختی، دیگه حرفی با تو ندارم!", 0.95, 0.80, 0.70, 0.85),
    ("happiness", "باورم نمیشه! انجامش دادیم! ما بردیم، بالاخره بردیم!", 0.80, 0.70, 0.65, 0.95),
    ("excitement", "آفرین! آفرین! چه تعقیب باورنکردنی‌ای بود، همه‌جا رو لرزوندیم!", 0.85, 0.75, 0.65, 0.90),
    ("fear", "نه... نه، لطفاً! اون داره میاد، باید فرار کنیم، همین الان!", 0.80, 0.80, 0.65, 1.00),
    ("anxiety", "نمی‌دونم... نمی‌دونم چی کار کنم، قلبم داره از جا کنده میشه، سریع باش!", 0.75, 0.80, 0.65, 0.90),
    ("sadness", "من دیگه چیزی برای از دست دادن ندارم... همه‌چیز تموم شده...", 0.40, 0.55, 0.60, 1.15),
    ("surprise", "چی؟! تو اینجا چی کار می‌کنی؟! این امکان نداره!", 0.75, 0.78, 0.65, 1.00),
    ("confidence", "تأیید فرماندهی، واحد اینترسپتور سر صحنه‌ست، من عقب‌نشینی می‌کنم.", 0.50, 0.55, 0.60, 1.00),
    ("urgent_aggressive", "مرکز، مرکز! مظنون مسلحه، همه عقب بکشید! عقب بکشید!", 0.80, 0.70, 0.65, 0.90),
]
FEMALE_REFS = [
    ("anger", "تو دروغ گفتی! همه‌چیز رو بهم ریختی، دیگه حرفی با تو ندارم!", 0.85, 0.75, 0.65, 0.92),
    ("happiness", "باورم نمیشه! انجامش دادیم! ما بردیم، بالاخره بردیم!", 0.80, 0.70, 0.65, 0.95),
    ("fear", "نه... نه، لطفاً! اون داره میاد، باید فرار کنیم، همین الان!", 0.80, 0.80, 0.65, 1.00),
    ("sadness", "من دیگه چیزی برای از دست دادن ندارم... همه‌چیز تموم شده...", 0.40, 0.55, 0.60, 1.15),
]

SOURCES = [
    ("male", "مرکز، مرکز! مظنون مسلحه، همه عقب بکشید، عقب بکشید!", MED),
    ("female", "وای نه، باورم نمیشه! همه‌چیز خراب شد، حالا چی کار کنیم؟", SHO),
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


def stats(path):
    import soundfile as sf
    import numpy as np
    info = sf.info(path)
    x, sr = sf.read(path)
    if x.ndim > 1:
        x = x[:, 0]
    rms = float((x ** 2).mean() ** 0.5) if len(x) else 0.0
    # بریدن رفرنس‌های بلند به ۱۰ ثانیه برای Seed-VC
    return {"duration_s": round(info.frames / info.samplerate, 2), "sample_rate": info.samplerate,
            "rms": round(rms, 4), "f0_median_hz": median_f0(x.astype("float32"), sr),
            "valid": info.samplerate == 24000 and info.frames > 0 and rms > 0.001}


def trim10(path):
    import soundfile as sf
    x, s = sf.read(path)
    if len(x) / s > 10.0:
        trimmed = path[:-4] + "_t10.wav"
        sf.write(trimmed, x[: int(10 * s)], s, subtype="PCM_16")
        return trimmed
    return path


def main():
    from chatterbox_engine import ChatterboxPersianEngine, HF_REPO
    from huggingface_hub import hf_hub_download

    out_dir = os.path.join(ROOT, "work", "output", "tests", "evc", "stage1")
    os.makedirs(out_dir, exist_ok=True)
    refs_dl = {rf: hf_hub_download(repo_id=HF_REPO, filename=rf) for rf in (MED, SHO)}

    eng = ChatterboxPersianEngine()
    t0 = time.time()
    eng.load()
    print(f"stage1 model loaded device={eng.device} in {round(time.time()-t0,1)}s", flush=True)

    manifest = {"sources": [], "refs": []}
    mpath = os.path.join(out_dir, "stage1_manifest.json")

    def dump():
        json.dump(manifest, open(mpath, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    for gender, text, rf in SOURCES:
        out = os.path.join(out_dir, f"source_neutral_{gender}.wav")
        if os.path.exists(out):
            try:
                st = stats(out)
                if st["valid"]:
                    e = {"file": os.path.basename(out), "gender": gender, "text": text,
                         "reference_file": rf, "settings": {"exaggeration": 0.45, "cfg_weight": 0.50, "temperature": 0.55},
                         "gen_seconds": 0, "note": "restored from previous run", **st}
                    manifest["sources"].append(e)
                    print("SKIP existing source", gender, flush=True)
                    dump()
                    continue
            except Exception:
                pass
        t1 = time.time()
        eng.synthesize(text, out, reference_wav=refs_dl[rf], exaggeration=0.45,
                       cfg_weight=0.50, temperature=0.55)
        e = {"file": os.path.basename(out), "gender": gender, "text": text,
             "reference_file": rf, "settings": {"exaggeration": 0.45, "cfg_weight": 0.50, "temperature": 0.55},
             "gen_seconds": round(time.time() - t1, 1), **stats(out)}
        manifest["sources"].append(e)
        print("OK source", gender, e["duration_s"], "s F0=", e["f0_median_hz"], flush=True)
        dump()

    for gender, reflist, rf in (("male", MALE_REFS, MED), ("female", FEMALE_REFS, SHO)):
        for key, text, exag, temp, cfg, ladj in reflist:
            out = os.path.join(out_dir, f"ref_{key}_{gender}.wav")
            _trimmed = out[:-4] + "_t10.wav"
            _existing = _trimmed if os.path.exists(_trimmed) else (out if os.path.exists(out) else None)
            if _existing:
                try:
                    st = stats(_existing)
                    if st["valid"]:
                        e = {"file": os.path.basename(_existing), "gender": gender, "emotion": key,
                             "text": text, "reference_file": rf,
                             "settings": {"exaggeration": exag, "cfg_weight": cfg, "temperature": temp},
                             "length_adjust_stage2": ladj, "gen_seconds": 0,
                             "note": "restored from previous run", **st}
                        manifest["refs"].append(e)
                        print(f"SKIP existing ref {key}/{gender}", flush=True)
                        dump()
                        continue
                except Exception:
                    pass
            t1 = time.time()
            eng.synthesize(text, out, reference_wav=refs_dl[rf], exaggeration=exag,
                           cfg_weight=cfg, temperature=temp)
            trimmed = trim10(out)
            e = {"file": os.path.basename(trimmed), "gender": gender, "emotion": key,
                 "text": text, "reference_file": rf,
                 "settings": {"exaggeration": exag, "cfg_weight": cfg, "temperature": temp},
                 "length_adjust_stage2": ladj, "gen_seconds": round(time.time() - t1, 1),
                 **stats(trimmed)}
            manifest["refs"].append(e)
            print(f"OK ref {key}/{gender} dur={e['duration_s']}s F0={e['f0_median_hz']}", flush=True)
            dump()

    print("stage1 done:", out_dir)
    return 0


if __name__ == "__main__":
    sys.exit(main())
