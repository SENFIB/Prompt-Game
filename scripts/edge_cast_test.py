#!/usr/bin/env python3
"""Cast test with the Edge-voice pipeline (scripts/dub_pipeline.py):
fixed voices fa-IR-FaridNeural (MAIN male), fa-IR-DavoodNeural (CO second
male, if listed by Microsoft, else Farid shifted) and fa-IR-DilaraNeural
(FEM real female voice), each with emotion prosody (rate/pitch/volume only —
Edge has no native emotion acting), then prep_speech (trim + pause cap
180ms + fades) and 48kHz output. Manifest = truth of record.
"""
import json, math, sys, time
from pathlib import Path

import numpy as np

ROOT = Path.cwd().resolve()
sys.path.insert(0, str(ROOT / "scripts"))
import dub_pipeline as dub

OUT = ROOT / "edge_results"
OUT.mkdir(parents=True, exist_ok=True)
SR = dub.OUT_SR


def log(*a):
    print("[edge-cast]", *a, flush=True)


def f0_median(y, sr):
    y = np.asarray(y, dtype=np.float64).reshape(-1)
    frame, hop = 2048, 512
    min_lag, max_lag = max(2, int(sr / 400)), int(sr / 50)
    vals = []
    for st in range(0, max(0, len(y) - frame), hop):
        seg = y[st:st + frame]
        seg = seg - seg.mean()
        if float(np.sqrt(np.mean(seg ** 2))) < 0.02:
            continue
        ac = np.correlate(seg, seg, mode="full")[len(seg) - 1:]
        if len(ac) <= max_lag or ac[0] <= 0:
            continue
        lag = min_lag + int(np.argmax(ac[min_lag:max_lag]))
        if ac[lag] > 0.3 * ac[0]:
            vals.append(sr / lag)
    return round(float(np.median(vals)), 1) if len(vals) >= 3 else None


def metrics(y, sr):
    y = np.asarray(y, dtype=np.float32).reshape(-1)
    rms = float(np.sqrt(np.mean(y ** 2))) if len(y) else 0.0
    frame = max(1, int(sr * 0.025))
    nfr = len(y) // frame
    dyn = 0.0
    if nfr > 4:
        fr = y[:nfr * frame].reshape(nfr, frame)
        dyn = float(np.std(np.log(np.sqrt(np.mean(fr ** 2, axis=1) + 1e-12) + 1e-9)))
    return {"duration_s": round(len(y) / sr, 3) if sr else 0,
            "rms_db": round(20 * math.log10(rms + 1e-12), 1),
            "logrms_std": round(dyn, 4),
            "f0_median_hz": f0_median(y, sr)}


def main():
    t0 = time.time()
    pron = dub.load_pronunciation_dict()
    manifest = {"pipeline": "dub_pipeline: pronunciation_dict -> edge-tts (rate/pitch/volume per emotion) -> prep_speech (trim, pause<=180ms, fades) -> 48kHz",
                "pronunciation_dict": pron, "results": []}
    try:
        fa = dub.list_fa_voices()
        manifest["fa_voices_listed"] = [{k: v.get(k) for k in ("ShortName", "Gender", "Locale")} for v in fa]
        names = {v.get("ShortName") for v in fa}
    except Exception as e:
        manifest["voice_list_error"] = f"{type(e).__name__}: {str(e)[:300]}"
        names = set()
        log("voice listing failed:", manifest["voice_list_error"])
        # fall back to the canonical pair from the other project
        names = {"fa-IR-FaridNeural", "fa-IR-DilaraNeural"}

    MAIN_V = "fa-IR-FaridNeural"
    CO_V = "fa-IR-DavoodNeural" if "fa-IR-DavoodNeural" in names else MAIN_V
    FEM_V = "fa-IR-DilaraNeural"
    manifest["cast"] = {"MAIN": MAIN_V, "CO": CO_V, "FEM": FEM_V,
                        "CO_note": "real second male voice" if CO_V != MAIN_V else "Davood not listed; Farid shifted (pitch -6Hz, rate -5%)"}
    log("CAST:", manifest["cast"])

    jobs = [
        dict(file="MAIN_neutral.wav", char="MAIN", voice=MAIN_V, emotion="neutral",
             text="توپ به سمت دروازه می‌رود و بازیکن با پای راست شوت می‌زند."),
        dict(file="MAIN_goal.wav", char="MAIN", voice=MAIN_V, emotion="goal_excitement",
             text="گل! گلللل! توپ رفت توی دروازه!"),
        dict(file="MAIN_anger.wav", char="MAIN", voice=MAIN_V, emotion="anger",
             text="این چه دفاعی است؟ چرا توپ را لو می‌دهی؟!"),
        dict(file="MAIN_fear.wav", char="MAIN", voice=MAIN_V, emotion="fear",
             text="اوووه... نزدیک بود! توپ به تیر دروازه خورد!"),
        dict(file="MAIN_sadness.wav", char="MAIN", voice=MAIN_V, emotion="sadness",
             text="گل خوردیم... حیف شد."),
        dict(file="CO_neutral.wav", char="CO", voice=CO_V, emotion="neutral",
             text="تیم میزبان نیمهٔ دوم را خیلی بهتر شروع کرده است."),
        dict(file="CO_surprise.wav", char="CO", voice=CO_V, emotion="surprise",
             text="وای! این ضربه را باور نمی‌کنم!"),
        dict(file="CO_fear.wav", char="CO", voice=CO_V, emotion="fear",
             text="مواظب باش... مواظب باش، دارد نزدیک می‌شود!"),
        dict(file="FEM_neutral.wav", char="FEM", voice=FEM_V, emotion="neutral",
             text="هواداران تیم‌شان را با تمام وجود تشویق می‌کنند."),
        dict(file="FEM_excitement.wav", char="FEM", voice=FEM_V, emotion="excitement",
             text="چه بازی هیجانی‌ای شده! گل دوم هم از راه رسید!"),
        dict(file="FEM_sadness.wav", char="FEM", voice=FEM_V, emotion="sadness",
             text="چه حیف... این موقعیت طلایی از دست رفت."),
    ]
    if "fa-IR-FatemehNeural" in names:
        jobs.append(dict(file="FEM2_neutral.wav", char="FEM2", voice="fa-IR-FatemehNeural", emotion="neutral",
                         text="هواداران تیم‌شان را با تمام وجود تشویق می‌کنند."))
    if CO_V == MAIN_V:
        for j in jobs:
            if j["char"] == "CO":
                er, ep, _ev = dub.EMOTION_PROSODY[j["emotion"]]
                base_rate = int(str(er).rstrip("%"))
                base_pitch = int(str(ep).replace("Hz", ""))
                j["rate"] = f"{base_rate - 5:+d}%"
                j["pitch"] = f"{base_pitch - 6:+d}Hz"

    generated = {}
    for job in jobs:
        rec = {"file": job["file"], "character": job["char"], "emotion": job["emotion"],
               "requested_voice": job["voice"]}
        try:
            y, info = dub.synthesize_line(job["text"], job["voice"], emotion=job["emotion"],
                                          pron_dict=pron, rate=job.get("rate"), pitch=job.get("pitch"))
            if len(y) < SR // 4:
                raise RuntimeError(f"output too short: {len(y)} samples")
            dub.write_wav(OUT / job["file"], y, SR)
            generated[job["file"]] = y
            rec.update({"status": "ok", "info": info, "metrics": metrics(y, SR)})
            log(job["file"], "ok", rec["metrics"], "prep:", {k: info.get(k) for k in ("pauses_capped", "orig_s", "proc_s")})
        except Exception as e:
            import traceback
            rec.update({"status": f"FAILED {type(e).__name__}: {str(e)[:260]}",
                        "traceback_tail": traceback.format_exc()[-1200:]})
            log(job["file"], "FAILED", type(e).__name__, str(e)[:200])
        manifest["results"].append(rec)
        (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")

    try:
        order = ["MAIN_neutral.wav", "MAIN_anger.wav", "MAIN_goal.wav", "MAIN_fear.wav", "MAIN_sadness.wav"]
        seq = [generated[f] for f in order if f in generated]
        if seq:
            gap = np.zeros(int(SR * 0.4), dtype=np.float32)
            parts = []
            for i, yy in enumerate(seq):
                if i:
                    parts.append(gap)
                parts.append(yy)
            comp = np.concatenate(parts)
            dub.write_wav(OUT / "comparison_MAIN_emotions.wav", comp, SR)
            manifest["comparison"] = {"file": "comparison_MAIN_emotions.wav",
                                      "order": [f for f in order if f in generated],
                                      "metrics": metrics(comp, SR)}
            log("comparison done:", manifest["comparison"]["metrics"])
    except Exception as e:
        manifest["comparison_error"] = f"{type(e).__name__}: {str(e)[:200]}"

    manifest["total_seconds"] = round(time.time() - t0, 1)
    (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    ok = sum(1 for r in manifest["results"] if r.get("status") == "ok")
    log("done. ok:", ok, "/", len(jobs), "seconds:", manifest["total_seconds"])


if __name__ == "__main__":
    main()
