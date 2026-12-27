#!/usr/bin/env python3
"""Round 2 emotional test with FIXED CAST voices (user feedback).

Casting (identity MUST stay constant per character across emotions):
  MAIN  - main commentator, fixed deep male voice (medghalchi ref from the
          Persian-Expressive checkpoint repo, proven in round 0/1).
  CO    - co-commentator, a SECOND distinct male voice: one ShEMO speaker
          chosen once (neutral clip, F0 clearly different from MAIN),
          same ref clip for every CO line.
  FEM   - female analyst (occasional): shokoofandeh ref from the checkpoint
          repo if present, else one consistent ShEMO female speaker.

Emotion is then driven ONLY by generation parameters (exaggeration / cfg /
temperature) + expressive text punctuation, NOT by swapping refs.
Goal and surprise get a 3-variant parameter sweep (exaggeration 0.70/0.85/1.00)
so the user can pick by ear. Outputs are peak-normalized to 0.95 (documented).
ShEMO audio is used transiently as conditioning only; it is never committed
or redistributed. Outputs: cast_results/*.wav + manifest.json + CAST_REPORT.md
"""
import json, math, re, time, zipfile, io
from pathlib import Path

SR = 24000
WORK = Path("cast_work"); OUT = Path("cast_results")
WORK.mkdir(exist_ok=True); OUT.mkdir(exist_ok=True)

SHEMO_URLS = {
    "female": ["https://github.com/mansourehk/ShEMO/raw/master/female.zip"],
    "male": ["https://github.com/mansourehk/ShEMO/raw/master/male.zip"],
}
EMO_CODE = {"A": "anger", "F": "fear", "H": "happiness", "S": "sadness", "W": "surprise", "N": "neutral"}
RE_NAME = re.compile(r"([MF])(\d{2})([AHFNWS])(\d{2})\.wav", re.I)

# character -> (text, emotion, exaggeration, cfg, temperature, variant_tag)
JOBS = [
    # MAIN commentator (fixed male ref)
    ("MAIN", "happiness", "گل! گل! چه شوتی زد! استادیوم منفجر شد!", 0.70, 0.45, 0.75, "goal_v1"),
    ("MAIN", "happiness", "گل! گل! چه شوتی زد! استادیوم منفجر شد!", 0.85, 0.45, 0.75, "goal_v2"),
    ("MAIN", "happiness", "گل! گل! چه شوتی زد! استادیوم منفجر شد!", 1.00, 0.40, 0.80, "goal_v3"),
    ("MAIN", "anger", "این خطا چیه آخه؟! داور باید کارت قرمز نشون می‌داد!", 0.80, 0.45, 0.70, "anger"),
    ("MAIN", "neutral", "بازی با سوت داور آغاز شد. هر دو تیم هجومی بازی می‌کنند.", 0.35, 0.50, 0.60, "kickoff"),
    # CO commentator (fixed second male ref)
    ("CO", "surprise", "چی؟! این توپ چطور مستقیم رفت توی دروازه؟!", 0.70, 0.45, 0.75, "surprise_v1"),
    ("CO", "surprise", "چی؟! این توپ چطور مستقیم رفت توی دروازه؟!", 0.85, 0.45, 0.75, "surprise_v2"),
    ("CO", "surprise", "چی؟! این توپ چطور مستقیم رفت توی دروازه؟!", 1.00, 0.40, 0.80, "surprise_v3"),
    ("CO", "fear", "نه نه نه... توپ داره میره سمت دروازه... خدایا کمک کن!", 0.75, 0.45, 0.75, "fear"),
    # FEMALE analyst (fixed female ref, occasional)
    ("FEM", "happiness", "این پاس، پاسِ گل بود! فوق‌العاده!", 0.70, 0.45, 0.70, "fem_goal_react"),
    ("FEM", "sadness", "حیف... این فرصت طلایی از دست رفت.", 0.55, 0.45, 0.65, "fem_sad"),
    ("FEM", "neutral", "تیم میزبان مالکیت توپ را در دست دارد اما هنوز گل نزده.", 0.35, 0.50, 0.60, "fem_analysis"),
]


def log(*a):
    print("[cast]", *a, flush=True)


def download(urls, dest: Path):
    import requests
    for url in urls:
        try:
            r = requests.get(url, timeout=600, stream=True)
            r.raise_for_status()
            with open(dest, "wb") as f:
                for chunk in r.iter_content(1 << 20):
                    f.write(chunk)
            log("downloaded", dest, dest.stat().st_size // (1 << 20), "MB")
            return True
        except Exception as e:
            log("download failed", url, type(e).__name__, str(e)[:150])
    return False


def wav_stats(path):
    import numpy as np, soundfile as sf
    y, sr = sf.read(str(path), dtype="float32", always_2d=False)
    if y.ndim > 1:
        y = y.mean(axis=1)
    dur = len(y) / sr
    rms = float(np.sqrt(np.mean(y ** 2))) if len(y) else 0.0
    peak = float(np.max(np.abs(y))) if len(y) else 0.0
    frame = max(1, int(sr * 0.025))
    nfr = len(y) // frame
    if nfr > 4:
        fr = y[: nfr * frame].reshape(nfr, frame)
        fr_rms = np.sqrt(np.mean(fr ** 2, axis=1) + 1e-12)
        dyn = float(np.std(np.log(fr_rms + 1e-9)))
    else:
        dyn = 0.0
    return {"duration_s": round(dur, 3), "sample_rate": sr,
            "rms": round(rms, 5), "rms_db": round(20 * math.log10(rms + 1e-12), 1),
            "peak": round(peak, 4), "logrms_std": round(dyn, 4)}


def f0_stats(path):
    try:
        import librosa, numpy as np, soundfile as sf
        y, sr = sf.read(str(path), dtype="float32", always_2d=False)
        if y.ndim > 1:
            y = y.mean(axis=1)
        if len(y) < sr // 2:
            return {}
        f0 = librosa.yin(y, fmin=50, fmax=500, sr=sr, frame_length=2048)
        frame = 512
        n = len(y) // frame
        if n < 4:
            return {}
        fr = y[: n * frame].reshape(n, frame)
        e = np.sqrt(np.mean(fr ** 2, axis=1) + 1e-12)
        gate = e.max() * 0.1
        m = min(len(f0), len(e))
        f0v = f0[:m][e[:m] > gate]
        f0v = f0v[(f0v > 50) & (f0v < 500)]
        if len(f0v) < 8:
            return {}
        med = float(np.median(f0v))
        iqr = float(np.percentile(f0v, 75) - np.percentile(f0v, 25))
        return {"f0_median_hz": round(med, 1),
                "f0_iqr_pct": round(100.0 * iqr / med, 1) if med else 0.0}
    except Exception as e:
        log("f0 failed for", path, type(e).__name__, str(e)[:120])
        return {}


def convert24k(src: Path, dst: Path):
    import torchaudio
    wav, sr = torchaudio.load(str(src))
    if wav.shape[0] > 1:
        wav = wav.mean(dim=0, keepdim=True)
    if sr != SR:
        wav = torchaudio.functional.resample(wav, sr, SR)
    torchaudio.save(str(dst), wav, SR)
    return dst


def pick_fixed_speaker(zip_path: Path, gender: str, f0_lo: float, f0_hi: float):
    """Pick ONE speaker + ONE consistent neutral clip by quality criteria:
    duration 3.5-6.5s, loud (rms_db > -27), high dynamics, F0 in [f0_lo, f0_hi].
    Scans neutral clips first (clean identity), falls back to any emotion."""
    import numpy as np, soundfile as sf
    candidates = []
    with zipfile.ZipFile(zip_path) as z:
        names = [n for n in z.namelist() if n.lower().endswith(".wav")]
        rnd = names[:: max(1, len(names) // 260)][:260]  # stratified sample for speed
        for name in rnd:
            m = RE_NAME.search(name)
            if not m:
                continue
            g, spk, code, _ = m.group(1).upper(), m.group(2), m.group(3).upper(), m.group(4)
            if g != gender:
                continue
            try:
                data = z.read(name)
                y, sr = sf.read(io.BytesIO(data), dtype="float32", always_2d=False)
            except Exception:
                continue
            if y.ndim > 1:
                y = y.mean(axis=1)
            dur = len(y) / sr
            if not (3.5 <= dur <= 6.5):
                continue
            rms = float(np.sqrt(np.mean(y ** 2)) + 1e-12)
            rms_db = 20 * math.log10(rms)
            if rms_db < -27:
                continue
            tmp = WORK / f"_probe_{gender}.wav"
            sf.write(str(tmp), y, sr)
            f0 = f0_stats(tmp)
            med = f0.get("f0_median_hz", 0)
            if not (f0_lo <= med <= f0_hi):
                continue
            st = wav_stats(tmp)
            emo_bonus = 0.6 if code == "N" else 0.0
            score = st["logrms_std"] - 0.05 * abs(dur - 5.0) + emo_bonus
            candidates.append({"speaker": g + spk, "file": Path(name).name, "code": code,
                               "zip_name": name, "stats": st, "f0": f0, "score": score})
    if not candidates:
        return None
    candidates.sort(key=lambda c: -c["score"])
    best = candidates[0]
    # materialize best clip at 24kHz
    with zipfile.ZipFile(zip_path) as z:
        raw = z.read(best["zip_name"])
    src = WORK / f"cast_{gender}_{best['speaker']}_{best['file']}"
    src.write_bytes(raw)
    out24 = WORK / f"cast_{gender}_{best['speaker']}_24k.wav"
    convert24k(src, out24)
    best["path24k"] = str(out24)
    log("FIXED SPEAKER", gender, best["speaker"], best["file"], best["stats"], best["f0"])
    return best


def get_checkpoint_char_refs():
    out = {}
    try:
        from huggingface_hub import HfApi, hf_hub_download
        files = HfApi().list_repo_files("ramin-mahmoodi/Chatterbox-Persian-Expressive")
        wavish = [f for f in files if f.lower().endswith(".wav")]
        log("checkpoint repo audio files:", wavish[:20])
        for tag, needle in [("MAIN", "medghalchi"), ("FEM", "shokoofandeh")]:
            hit = next((f for f in wavish if needle in f.lower()), None)
            if hit:
                p = hf_hub_download(repo_id="ramin-mahmoodi/Chatterbox-Persian-Expressive", filename=hit)
                out[tag] = {"hf_file": hit, "path": p, "stats": wav_stats(Path(p)), **f0_stats(Path(p))}
                log("char ref", tag, out[tag])
    except Exception as e:
        log("char ref fetch failed:", type(e).__name__, str(e)[:200])
    return out


def load_model():
    import torch
    from chatterbox.mtl_tts import ChatterboxMultilingualTTS
    from huggingface_hub import hf_hub_download
    from safetensors.torch import load_file
    t0 = time.time()
    model = ChatterboxMultilingualTTS.from_pretrained(device="cpu")
    ckpt = hf_hub_download(repo_id="ramin-mahmoodi/Chatterbox-Persian-Expressive",
                           filename="t3_fa_expressive.safetensors")
    sd = load_file(ckpt, device="cpu")
    sd = {k: v for k, v in sd.items() if not k.startswith("patched_model.")}
    missing_unexpected = model.t3.load_state_dict(sd, strict=True)
    model.t3.eval()
    log(f"model loaded in {time.time()-t0:.1f}s strict={missing_unexpected}")
    return model, time.time() - t0


def generate(model, text, ref_path, exaggeration, cfg, temp, seed=42):
    import torch
    torch.manual_seed(seed)
    kw = dict(language_id=None, exaggeration=float(exaggeration),
              cfg_weight=float(cfg), temperature=float(temp), repetition_penalty=1.6)
    if ref_path:
        kw["audio_prompt_path"] = str(ref_path)
    t0 = time.time()
    wav = model.generate(text, **kw)
    import numpy as np
    arr = wav.detach().cpu().float().squeeze().numpy() if hasattr(wav, "detach") else np.asarray(wav).squeeze()
    return arr, time.time() - t0, kw


def save_wav_normalized(arr, path, peak_target=0.95):
    import numpy as np, soundfile as sf
    arr = np.clip(np.asarray(arr, dtype=np.float32).reshape(-1), -1.0, 1.0)
    peak = float(np.max(np.abs(arr))) if len(arr) else 0.0
    pre_peak = peak
    if peak > 1e-6:
        arr = arr * (peak_target / peak)
    # 10 ms fade in/out to avoid clicks
    n = min(len(arr) // 2, int(len(arr) * 0.01) + 1, 480)
    if n > 4 and len(arr) > 2 * n:
        ramp = np.linspace(0.0, 1.0, n, dtype=np.float32)
        arr[:n] *= ramp
        arr[-n:] *= ramp[::-1]
    sf.write(str(path), arr, SR, subtype="PCM_16")
    return {"pre_norm_peak": round(pre_peak, 4), "normalized_to_peak": peak_target}


def composite_score(st):
    """Expressiveness proxy for ranking goal/surprise variants."""
    s = st.get("logrms_std", 0) + 0.02 * st.get("f0_iqr_pct", 0)
    if st.get("rms_db", -99) < -26:
        s -= 1.0
    if st.get("duration_s", 0) > 8 or st.get("duration_s", 0) < 0.8:
        s -= 1.5
    return round(s, 3)


def main():
    t_start = time.time()
    manifest = {"engine": "Chatterbox Persian Expressive (ramin-mahmoodi t3_fa_expressive.safetensors on ResembleAI/chatterbox base)",
                "device": "cpu", "seed": 42, "round": 2,
                "casting": {}, "results": []}

    # --- fixed cast refs -------------------------------------------------
    ckpt = get_checkpoint_char_refs()
    cast_refs = {}
    if "MAIN" in ckpt:
        cast_refs["MAIN"] = ckpt["MAIN"]["path"]
        manifest["casting"]["MAIN"] = {"source": "checkpoint repo sample", **ckpt["MAIN"]}
    if "FEM" in ckpt:
        cast_refs["FEM"] = ckpt["FEM"]["path"]
        manifest["casting"]["FEM"] = {"source": "checkpoint repo sample", **ckpt["FEM"]}

    male_zip = WORK / "shemo_male.zip"
    if download(SHEMO_URLS["male"], male_zip):
        co = pick_fixed_speaker(male_zip, "M", 115, 185)  # distinct from MAIN (~85Hz)
        if co:
            cast_refs["CO"] = co["path24k"]
            manifest["casting"]["CO"] = {"source": "ShEMO fixed speaker (conditioning only, not redistributed)",
                                         "speaker": co["speaker"], "file": co["file"], "stats": co["stats"], "f0": co["f0"]}
    female_zip = WORK / "shemo_female.zip"
    if "FEM" not in cast_refs and download(SHEMO_URLS["female"], female_zip):
        fem = pick_fixed_speaker(female_zip, "F", 185, 270)
        if fem:
            cast_refs["FEM"] = fem["path24k"]
            manifest["casting"]["FEM"] = {"source": "ShEMO fixed speaker (conditioning only, not redistributed)",
                                          "speaker": fem["speaker"], "file": fem["file"], "stats": fem["stats"], "f0": fem["f0"]}
    if "CO" not in cast_refs and "MAIN" in cast_refs:
        cast_refs["CO"] = cast_refs["MAIN"]  # fallback only; will be flagged in report
        manifest["casting"]["CO"] = {"source": "FALLBACK: same as MAIN (ShEMO pick failed)"}
    log("cast_refs:", cast_refs)
    manifest["cast_ref_paths"] = cast_refs

    # --- model + generation ----------------------------------------------
    model, load_s = load_model()
    manifest["load_seconds"] = round(load_s, 1)

    for (char, emo, text, exagg, cfg, temp, tag) in JOBS:
        ref = cast_refs.get(char)
        fname = f"{char}_{tag}.wav"
        rec = {"file": fname, "character": char, "emotion": emo, "text": text,
               "exaggeration": exagg, "cfg_weight": cfg, "temperature": temp, "seed": 42,
               "ref": ref}
        try:
            arr, gen_s, kw = generate(model, text, ref, exagg, cfg, temp)
            norm = save_wav_normalized(arr, OUT / fname)
            st = wav_stats(OUT / fname); st.update(f0_stats(OUT / fname))
            rec.update({"status": "ok", "gen_seconds": round(gen_s, 1), "normalization": norm,
                        "metrics": st, "score": composite_score({**st})})
            log(fname, st, "score", rec["score"])
        except Exception as e:
            rec.update({"status": f"FAILED {type(e).__name__}: {str(e)[:250]}"})
            log(fname, "FAILED", type(e).__name__, str(e)[:200])
        manifest["results"].append(rec)
        (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")

    # best variant per sweep group
    for group, prefix in [("goal", "MAIN_goal_v"), ("surprise", "CO_surprise_v")]:
        cand = [r for r in manifest["results"] if r["file"].startswith(prefix) and r.get("status") == "ok"]
        if cand:
            best = max(cand, key=lambda r: r["score"])
            manifest.setdefault("best_variants", {})[group] = best["file"]
            log("BEST", group, best["file"], "score", best["score"])

    manifest["total_seconds"] = round(time.time() - t_start, 1)
    (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")

    # --- report ------------------------------------------------------------
    lines = ["# Round 2 — fixed cast emotional test (real audio)",
             "",
             "Casting: MAIN = fixed deep male commentator; CO = fixed second male; FEM = fixed female (occasional).",
             "Same ref clip per character for ALL its lines; emotion driven by parameters only.",
             "Outputs peak-normalized to 0.95. Metrics: logRMS-std (energy dynamics), F0 IQR% (pitch variation).",
             ""]
    lines.append("## Cast refs")
    lines.append("```json")
    lines.append(json.dumps(manifest["casting"], ensure_ascii=False, indent=1)[:1800])
    lines.append("```")
    lines.append("")
    lines.append("| file | char | emotion | exagg | dur(s) | RMS dB | logRMS-std | F0 med | F0 IQR% | score |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|")
    for r in manifest["results"]:
        if r.get("status") == "ok":
            m = r["metrics"]
            lines.append(f"| {r['file']} | {r['character']} | {r['emotion']} | {r['exaggeration']} | "
                         f"{m.get('duration_s')} | {m.get('rms_db')} | {m.get('logrms_std')} | "
                         f"{m.get('f0_median_hz')} | {m.get('f0_iqr_pct')} | {r.get('score')} |")
        else:
            lines.append(f"| {r['file']} | {r['character']} | {r['emotion']} | {r['exaggeration']} | FAILED: {r.get('status','')[:80]} | | | | | |")
    lines.append("")
    lines.append(f"Best goal variant (metrics): {manifest.get('best_variants',{}).get('goal')} — listening decides.")
    lines.append(f"Best surprise variant (metrics): {manifest.get('best_variants',{}).get('surprise')} — listening decides.")
    lines.append("")
    lines.append("## Round 1 comparison (goal line)")
    lines.append("- R1 goal_A_baseline: logRMS-std 1.738, F0 IQR 56.5%, RMS -16.3 dB (default voice, not a character)")
    lines.append("- R1 goal_B_emoref (male happy ref): logRMS-std 1.286, F0 IQR 13.6%, RMS -34.6 dB (quiet/flat - FAILED)")
    lines.append("- R1 goal_C_best: logRMS-std 1.144, F0 IQR 12.3%, RMS -34.3 dB (quiet/flat - FAILED)")
    lines.append("- R1 char_male_happy: logRMS-std 2.012, F0 IQR 38.9%, RMS -15.6 dB, F0 85.8 Hz")
    lines.append("")
    lines.append("## Notes")
    lines.append("- ShEMO: no LICENSE file in repo; paper states free academic use. Audio used only as transient conditioning on the runner; not included in outputs.")
    lines.append("- Fixed-cast refs keep identity; expression comes from exaggeration/cfg/temperature + text. Final judge of 'feeling' is listening.")
    lines.append(f"- Total runtime: {manifest['total_seconds']}s")
    (OUT / "CAST_REPORT.md").write_text("\n".join(lines), encoding="utf-8")
    log("done. results:", [(r["file"], r.get("status")) for r in manifest["results"]])


if __name__ == "__main__":
    main()
