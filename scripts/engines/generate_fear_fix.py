#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
generate_fear_fix.py — ساخت واریانت‌های B و C خط ترس که در اجرای قبلی به‌علت
عبارت تک‌کلمه‌ای «نه...» (خروجی خالی موتور) شکست خوردند.
عبارت‌های خیلی کوتاه (<۳ حرف) با عبارت بعدی ادغام می‌شوند؛ هر بخش جداگانه
try می‌شود تا یک بخش خراب کل خط را نکشد.
خروجی روی همان شاخه نتایج قبلی (emotion_lab/fear_female_B_performed.wav و C) می‌نشیند.
"""
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)

TEXT = "نه... نه، لطفاً! اون داره میاد، باید فرار کنیم، همین الان!"
REF_FILE = "samples/05_shokoofandeh_expressive.wav"
ARC0, ARC1, TEMP_B = 0.50, 0.80, 0.80


def split_phrases(text):
    sentences = [s.strip() for s in re.findall(r"[^.!?…]+(?:\.\.\.|[.!?…]+)?", text) if s.strip()]
    phrases = []
    for s in sentences:
        if "،" in s:
            bits = re.findall(r"[^،]+،?", s)
            phrases.extend(b.strip() for b in bits if b.strip())
        else:
            phrases.append(s)
    # ادغام عبارت‌های خیلی کوتاه با بعدی (علت خطای قبلی: عبارت ۲حرفی)
    merged = []
    buf = ""
    for ph in phrases:
        buf = (buf + " " + ph).strip() if buf else ph
        alnum = re.sub(r"[^\w]", "", buf, flags=re.UNICODE)
        if len(alnum) >= 3:
            merged.append(buf)
            buf = ""
    if buf:
        if merged:
            merged[-1] = merged[-1] + " " + buf
        else:
            merged.append(buf)
    return merged


def pause_after(phrase):
    if "..." in phrase or "…" in phrase:
        return 0.55
    if "!" in phrase:
        return 0.30
    if "؟" in phrase or "?" in phrase:
        return 0.38
    if "،" in phrase:
        return 0.18
    return 0.28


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
    return {"duration_s": round(info.frames / info.samplerate, 2),
            "sample_rate": info.samplerate, "rms": round(rms, 4),
            "peak": round(float(np.max(np.abs(x))), 3) if len(x) else 0.0,
            "f0_median_hz": median_f0(x.astype("float32"), sr),
            "valid": info.samplerate == 24000 and info.frames > 0 and rms > 0.001}


def norm_peak(x, target=0.89):
    import numpy as np
    p = float(np.max(np.abs(x))) if len(x) else 0.0
    return x * (target / p) if p > target else x


def main():
    from chatterbox_engine import ChatterboxPersianEngine, HF_REPO, audit_environment
    from huggingface_hub import hf_hub_download
    import soundfile as sf
    import numpy as np

    out_dir = os.path.join(ROOT, "work", "output", "tests", "chatterbox", "emotion_lab")
    os.makedirs(out_dir, exist_ok=True)
    ref = hf_hub_download(repo_id=HF_REPO, filename=REF_FILE)
    x, s = sf.read(ref)
    if len(x) / s > 10.0:
        ref = ref[:-4] + "_trim10s.wav"
        sf.write(ref, x[: int(10 * s)], s)

    eng = ChatterboxPersianEngine()
    t0 = time.time()
    eng.load()
    load_s = round(time.time() - t0, 1)
    print(f"model loaded device={eng.device} in {load_s}s", flush=True)

    phrases = split_phrases(TEXT)
    n = len(phrases)
    print("phrases:", phrases, flush=True)
    out_b = os.path.join(out_dir, "fear_female_B_performed.wav")
    t1 = time.time()
    chunks, seg_notes = [], []
    for i, ph in enumerate(phrases):
        frac = i / (n - 1) if n > 1 else 1.0
        exag = round(ARC0 + (ARC1 - ARC0) * frac, 3)
        tmp_wav = out_b[:-4] + f"_seg{i}.wav"
        print(f"  seg{i}/{n} exag={exag} text={ph!r}", flush=True)
        try:
            eng.synthesize(ph, tmp_wav, reference_wav=ref, exaggeration=exag,
                           cfg_weight=0.65, temperature=TEMP_B)
            seg, sr = sf.read(tmp_wav)
            if seg.ndim > 1:
                seg = seg[:, 0]
            if len(seg) == 0:
                raise RuntimeError("empty segment audio")
            os.remove(tmp_wav)
            seg_notes.append({"phrase": ph, "exaggeration": exag, "status": "ok"})
        except Exception as e:
            seg_notes.append({"phrase": ph, "exaggeration": exag, "status": f"failed: {e!r}"})
            seg = np.zeros(int(0.3 * 24000), dtype="float32")
            sr = 24000
        chunks.append(norm_peak(seg.astype("float32")))
        if i < n - 1:
            chunks.append(np.zeros(int(pause_after(ph) * sr), dtype="float32"))
    mix = np.concatenate(chunks)
    sf.write(out_b, norm_peak(mix), 24000, subtype="PCM_16")
    gen_b = round(time.time() - t1, 1)
    # مانیفست موقت بلافاصله بعد از B تا حتی اگر C فروپاشید B و گزارشش حفظ شود
    json.dump({"stage": "B_done", "b_stats": stats(out_b), "segments": seg_notes,
               "gen_b_seconds": gen_b},
              open(os.path.join(out_dir, "fear_progress.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("B written:", stats(out_b), flush=True)

    out_c = os.path.join(out_dir, "fear_female_C_selfref.wav")
    t1 = time.time()
    c_error = None
    try:
        eng.synthesize(TEXT, out_c, reference_wav=out_b, exaggeration=0.65,
                       cfg_weight=0.75, temperature=0.70)
        gen_c = round(time.time() - t1, 1)
    except Exception as e:
        import traceback
        traceback.print_exc()
        c_error = repr(e)
        gen_c = round(time.time() - t1, 1)

    entry = {"line": "fear_female", "text": TEXT, "emotion": "fear_panic",
             "reference_file": REF_FILE, "phrases": phrases, "segments": seg_notes,
             "B_performed": {**stats(out_b), "gen_seconds": gen_b,
                             "settings": {"arc_exaggeration": [round(ARC0 + (ARC1 - ARC0) * (i / (n - 1)) if n > 1 else ARC1, 3) for i in range(n)],
                                          "cfg_weight": 0.65, "temperature": TEMP_B}},
             "C_selfref": ({**stats(out_c), "gen_seconds": gen_c,
                            "settings": {"exaggeration": 0.65, "cfg_weight": 0.75, "temperature": 0.70,
                                         "reference": "B_performed output (emotional self-reference)"}}
                           if c_error is None else {"error": c_error, "gen_seconds": gen_c})}
    json.dump({"lines": [entry], "load_seconds": load_s, "device": eng.device,
               "audit": audit_environment(probe_network=False), "note": "fear B/C fix run; A from previous run"},
              open(os.path.join(out_dir, "fear_fix_manifest.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("OK fear B dur=", entry["B_performed"]["duration_s"], "C dur=", entry["C_selfref"]["duration_s"], flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
