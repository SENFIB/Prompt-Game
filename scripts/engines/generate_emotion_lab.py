#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
generate_emotion_lab.py — آزمایشگاه بازیگری احساسی Chatterbox Persian Expressive.

هدف: مقایسه عینی سه روش اجرا روی یک متن و یک رفرنس ثابت:
  A) پایه (روش فعلی): تک‌پاس، exaggeration ثابت، cfg=0.50، temp=0.60
  B) اجراشده: جمله به عبارت‌ها تقسیم می‌شود؛ هر عبارت exaggeration روی یک قوس
     (شروع ملایم -> اوج) + temperature بالاتر + cfg بالاتر می‌گیرد و بین عبارت‌ها
     مکث نمایشی (بر اساس نقطه‌گذاری) درج می‌شود. هویت رفرنس ثابت می‌ماند.
  C) رفرنس احساسی خودصدا (فقط خشم و ترس): خروجی B به‌عنوان رفرنس احساسی برای
     یک پاس دوم کامل استفاده می‌شود (cfg=0.75) — تست تقویت احساس با ریسک drift هویت.

همه پارامترها واقعی و پشتیبانی‌شده‌اند (exaggeration/temperature/cfg_weight/
repetition_penalty/min_p/audio_prompt_path)؛ تگ احساس ساختگی وجود ندارد.
خروجی: work/output/tests/chatterbox/emotion_lab/*.wav + manifest.json
"""
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)

# (کلید، متن فارسی، رفرنس، احساس، baseline_exag، arc_start، arc_peak، temp_B، pause_scale)
LINES = [
    ("anger_male",
     "تو دروغ گفتی! همه‌چیز رو بهم ریختی، دیگه حرفی با تو ندارم!",
     "samples/04_yakideh_drama.wav", "anger_rage", 0.70, 0.55, 0.85, 0.75, 1.0),
    ("fear_female",
     "نه... نه، لطفاً! اون داره میاد، باید فرار کنیم، همین الان!",
     "samples/05_shokoofandeh_expressive.wav", "fear_panic", 0.68, 0.50, 0.80, 0.80, 1.0),
    ("urgency_male_radio",
     "مرکز، مرکز! مظنون مسلحه، همه عقب بکشید! عقب بکشید!",
     "samples/03_medghalchi_epic.wav", "urgency_tension", 0.66, 0.60, 0.78, 0.70, 0.8),
    ("sadness_female",
     "من دیگه چیزی برای از دست دادن ندارم... همه‌چیز تموم شده...",
     "samples/01_mana_cinema.wav", "sadness_grief", 0.42, 0.48, 0.38, 0.55, 1.6),
    ("excitement_male",
     "باورم نمیشه! انجامش دادیم! ما بردیم، بالاخره بردیم!",
     "samples/04_yakideh_drama.wav", "happiness_excitement", 0.65, 0.60, 0.80, 0.75, 0.9),
    ("surprise_female",
     "چی؟! تو اینجا چی کار می‌کنی؟! این امکان نداره!",
     "samples/05_shokoofandeh_expressive.wav", "surprise_shock", 0.62, 0.45, 0.75, 0.78, 1.0),
]
SELF_REF_KEYS = {"anger_male", "fear_female"}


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


def split_phrases(text):
    """تقسیم روی مرزهای جمله؛ «...» یک نقطه‌گذاری واحد است و همراه عبارت می‌ماند.
    بعد هر جمله روی ویرگول فارسی هم به عبارت‌های کوتاه‌تر تقسیم می‌شود."""
    sentences = [s.strip() for s in re.findall(r"[^.!?…]+(?:\.\.\.|[.!?…]+)?", text) if s.strip()]
    phrases = []
    for s in sentences:
        if "،" in s:
            bits = re.findall(r"[^،]+،?", s)
            phrases.extend(b.strip() for b in bits if b.strip())
        else:
            phrases.append(s)
    return phrases


def pause_after(phrase, scale):
    if "..." in phrase or "…" in phrase:
        base = 0.55
    elif "!" in phrase:
        base = 0.30
    elif "؟" in phrase or "?" in phrase:
        base = 0.38
    elif "،" in phrase:
        base = 0.18
    else:
        base = 0.28
    return base * scale


def stats(path):
    import soundfile as sf
    import numpy as np
    info = sf.info(path)
    x, sr = sf.read(path)
    if x.ndim > 1:
        x = x[:, 0]
    rms = float((x ** 2).mean() ** 0.5) if len(x) else 0.0
    return {
        "duration_s": round(info.frames / info.samplerate, 2),
        "sample_rate": info.samplerate,
        "rms": round(rms, 4),
        "peak": round(float(np.max(np.abs(x))), 3) if len(x) else 0.0,
        "f0_median_hz": median_f0(x.astype("float32"), sr),
        "valid": info.samplerate == 24000 and info.frames > 0 and rms > 0.001,
    }


def norm_peak(x, target=0.89):
    import numpy as np
    p = float(np.max(np.abs(x))) if len(x) else 0.0
    return x * (target / p) if p > target else x


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--lines", default="", help="comma-separated line keys to run (default: all)")
    args = ap.parse_args()
    from chatterbox_engine import ChatterboxPersianEngine, HF_REPO, audit_environment
    from huggingface_hub import hf_hub_download
    import soundfile as sf
    import numpy as np

    out_dir = os.path.join(ROOT, "work", "output", "tests", "chatterbox", "emotion_lab")
    os.makedirs(out_dir, exist_ok=True)

    refs = {}
    for _, _, rf, *_ in LINES:
        if rf not in refs:
            p = hf_hub_download(repo_id=HF_REPO, filename=rf)
            x, s = sf.read(p)
            if len(x) / s > 10.0:
                p = p[:-4] + "_trim10s.wav"
                sf.write(p, x[: int(10 * s)], s)
            refs[rf] = p
            print("ref ready:", rf)

    eng = ChatterboxPersianEngine()
    t0 = time.time()
    eng.load()
    load_s = round(time.time() - t0, 1)
    print(f"model loaded device={eng.device} in {load_s}s")

    manifest = []
    todo = [l for l in LINES if not args.lines or l[0] in args.lines.split(",")]
    for key, text, rf, emotion, base_exag, arc0, arc1, temp_b, pscale in todo:
        try:
            ref = refs[rf]
            phrases = split_phrases(text)
            n = max(len(phrases), 1)
            # ---- A: baseline تک‌پاس ----
            out_a = os.path.join(out_dir, f"{key}_A_baseline.wav")
            t1 = time.time()
            eng.synthesize(text, out_a, reference_wav=ref, exaggeration=base_exag,
                           cfg_weight=0.50, temperature=0.60)
            gen_a = round(time.time() - t1, 1)
            print(f"  {key} A done gen={gen_a}s", flush=True)
            # ---- B: اجراشده بخش‌بندی‌شده با قوس شدت + مکث ----
            out_b = os.path.join(out_dir, f"{key}_B_performed.wav")
            t1 = time.time()
            chunks = []
            for i, ph in enumerate(phrases):
                frac = (i / (n - 1)) if n > 1 else 1.0
                exag = round(arc0 + (arc1 - arc0) * frac, 3)
                tmp_wav = out_b[:-4] + f"_seg{i}.wav"
                print(f"  {key} B seg{i}/{n} exag={exag} text={ph!r}", flush=True)
                eng.synthesize(ph, tmp_wav, reference_wav=ref, exaggeration=exag,
                               cfg_weight=0.65, temperature=temp_b)
                seg, sr = sf.read(tmp_wav)
                if seg.ndim > 1:
                    seg = seg[:, 0]
                if len(seg) == 0:
                    seg = np.zeros(int(0.2 * sr), dtype="float32")
                chunks.append(norm_peak(seg.astype("float32")))
                if i < n - 1:
                    chunks.append(np.zeros(int(pause_after(ph, pscale) * sr), dtype="float32"))
                os.remove(tmp_wav)
            mix = np.concatenate(chunks) if chunks else np.zeros(0, dtype="float32")
            sf.write(out_b, norm_peak(mix), 24000, subtype="PCM_16")
            gen_b = round(time.time() - t1, 1)
            entry = {"line": key, "text": text, "emotion": emotion, "reference_file": rf,
                     "phrases": phrases,
                     "A_baseline": {**stats(out_a), "gen_seconds": gen_a,
                                    "settings": {"exaggeration": base_exag, "cfg_weight": 0.50,
                                                 "temperature": 0.60}},
                     "B_performed": {**stats(out_b), "gen_seconds": gen_b,
                                     "settings": {"arc_exaggeration": [round(arc0 + (arc1 - arc0) * (i / (n - 1)) if n > 1 else arc1, 3) for i in range(n)],
                                                  "cfg_weight": 0.65, "temperature": temp_b,
                                                  "pause_scale": pscale}}}
            # ---- C: رفرنس احساسی خودصدا (خشم/ترس) ----
            if key in SELF_REF_KEYS:
                out_c = os.path.join(out_dir, f"{key}_C_selfref.wav")
                t1 = time.time()
                eng.synthesize(text, out_c, reference_wav=out_b, exaggeration=0.65,
                               cfg_weight=0.75, temperature=0.70)
                entry["C_selfref"] = {**stats(out_c), "gen_seconds": round(time.time() - t1, 1),
                                      "settings": {"exaggeration": 0.65, "cfg_weight": 0.75,
                                                   "temperature": 0.70,
                                                   "reference": "B_performed output (emotional self-reference)"}}
            manifest.append(entry)
            print(f"OK {key}: A dur={entry['A_baseline']['duration_s']}s gen={gen_a}s | "
                  f"B dur={entry['B_performed']['duration_s']}s gen={gen_b}s"
                  + (f" | C dur={entry['C_selfref']['duration_s']}s" if "C_selfref" in entry else ""), flush=True)
        except Exception as e:
            import traceback
            traceback.print_exc()
            manifest.append({"line": key, "error": repr(e)})
            print(f"FAILED {key}: {e!r}", flush=True)
        json.dump({"lines": manifest, "load_seconds": load_s, "device": eng.device,
                   "audit": audit_environment(probe_network=False)},
                  open(os.path.join(out_dir, "emotion_lab_manifest.json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
    print("done:", out_dir)
    return 0


if __name__ == "__main__":
    sys.exit(main())
