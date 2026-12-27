#!/usr/bin/env python3
"""Round 3: VOICE HUNT. Rounds 1-2 (expressive ckpt + param tweaks) were
rejected by the user by ear. This round changes the fundamentals:

  ENGINES : (A) Persian-Expressive fine-tune (rounds 1-2) vs
            (B) STOCK ResembleAI Chatterbox Multilingual (language_id='fa')
  REFS    : EVERY .wav sample shipped in the checkpoint repo, classified by
            measured F0; male-classified refs (F0 < 150 Hz) are all tried.
  SEEDS   : 42 and 7 (generation variance is large; best-of-N by ear).
  LINES   : the three problem/control lines - goal, surprise, anger.

Outputs: hunt_results/<ENG>_<ref>_<line>_s<seed>.wav (peak-normalized 0.95)
         + manifest.json + HUNT_REPORT.md
The user picks engine+ref+seed by ear; only then is the cast locked.
"""
import gc, json, math, re, time
from pathlib import Path

SR = 24000
WORK = Path("hunt_work"); OUT = Path("hunt_results")
WORK.mkdir(exist_ok=True); OUT.mkdir(exist_ok=True)

LINES = [
    ("goal", "گل! گل! چه شوتی زد! استادیوم منفجر شد!", 0.80),
    ("surprise", "چی؟! این توپ چطور مستقیم رفت توی دروازه؟!", 0.80),
    ("anger", "این خطا چیه آخه؟! داور باید کارت قرمز نشون می‌داد!", 0.75),
]
SEEDS = [42, 7]
CFG, TEMP = 0.5, 0.8
MAX_MALE_REFS = 3


def log(*a):
    print("[hunt]", *a, flush=True)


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
        return {"f0_median_hz": round(med, 1), "f0_iqr_pct": round(100.0 * iqr / med, 1) if med else 0.0}
    except Exception as e:
        log("f0 failed for", path, type(e).__name__, str(e)[:120])
        return {}


def short_ref_name(p: str) -> str:
    stem = Path(p).stem
    stem = re.sub(r"[^A-Za-z0-9]+", "_", stem).strip("_")
    return stem[:28] or "ref"


def discover_refs():
    from huggingface_hub import HfApi, hf_hub_download
    files = HfApi().list_repo_files("ramin-mahmoodi/Chatterbox-Persian-Expressive")
    wavish = [f for f in files if f.lower().endswith(".wav")]
    log("repo wav files:", wavish)
    refs = []
    for f in wavish:
        try:
            p = hf_hub_download(repo_id="ramin-mahmoodi/Chatterbox-Persian-Expressive", filename=f)
            st = wav_stats(Path(p)); f0 = f0_stats(Path(p))
            med = f0.get("f0_median_hz", 999)
            refs.append({"hf_file": f, "path": p, "short": short_ref_name(f),
                         "stats": st, "f0": f0, "f0_median": med,
                         "male_candidate": med < 150})
            log("REF", f, st, f0)
        except Exception as e:
            log("ref failed", f, type(e).__name__, str(e)[:150])
    males = [r for r in refs if r["male_candidate"]]
    males.sort(key=lambda r: -(r["stats"].get("logrms_std", 0) + (0.3 if r["stats"].get("rms_db", -99) > -24 else 0)))
    chosen = males[:MAX_MALE_REFS]
    if not chosen and refs:  # fallback: lowest-F0 ref overall
        chosen = [min(refs, key=lambda r: r["f0_median"])]
    log("male refs chosen:", [(c["short"], c["f0_median"]) for c in chosen])
    return refs, chosen


def load_engine(kind):
    import torch
    from chatterbox.mtl_tts import ChatterboxMultilingualTTS
    t0 = time.time()
    model = ChatterboxMultilingualTTS.from_pretrained(device="cpu")
    if kind == "EXP":
        from huggingface_hub import hf_hub_download
        from safetensors.torch import load_file
        ckpt = hf_hub_download(repo_id="ramin-mahmoodi/Chatterbox-Persian-Expressive",
                               filename="t3_fa_expressive.safetensors")
        sd = load_file(ckpt, device="cpu")
        sd = {k: v for k, v in sd.items() if not k.startswith("patched_model.")}
        model.t3.load_state_dict(sd, strict=True)
    model.t3.eval()
    log(kind, "loaded in", round(time.time() - t0, 1), "s")
    return model


def generate(model, text, ref_path, language_id, exagg, seed):
    import torch, numpy as np
    torch.manual_seed(seed)
    kw = dict(language_id=language_id, exaggeration=float(exagg),
              cfg_weight=CFG, temperature=TEMP, repetition_penalty=1.6,
              audio_prompt_path=str(ref_path))
    t0 = time.time()
    wav = model.generate(text, **kw)
    arr = wav.detach().cpu().float().squeeze().numpy() if hasattr(wav, "detach") else np.asarray(wav).squeeze()
    return arr, round(time.time() - t0, 1)


def save_wav_normalized(arr, path, peak_target=0.95):
    import numpy as np, soundfile as sf
    arr = np.clip(np.asarray(arr, dtype=np.float32).reshape(-1), -1.0, 1.0)
    peak = float(np.max(np.abs(arr))) if len(arr) else 0.0
    if peak > 1e-6:
        arr = arr * (peak_target / peak)
    n = min(len(arr) // 2, 480)
    if n > 4 and len(arr) > 2 * n:
        ramp = np.linspace(0.0, 1.0, n, dtype=np.float32)
        arr[:n] *= ramp; arr[-n:] *= ramp[::-1]
    sf.write(str(path), arr, SR, subtype="PCM_16")


def composite(m):
    s = m.get("logrms_std", 0) + 0.02 * m.get("f0_iqr_pct", 0)
    if m.get("rms_db", -99) < -26:
        s -= 1.0
    if m.get("duration_s", 0) > 8 or m.get("duration_s", 0) < 0.8:
        s -= 1.5
    return round(s, 3)


def main():
    t_start = time.time()
    all_refs, male_refs = discover_refs()
    manifest = {"round": 3, "purpose": "engine x ref x seed hunt (user rejected rounds 1-2 by ear)",
                "all_repo_refs": all_refs, "male_refs_used": [r["short"] for r in male_refs],
                "lines": [{"id": i, "text": t, "exaggeration": e} for i, t, e in LINES],
                "seeds": SEEDS, "cfg": CFG, "temperature": TEMP, "results": []}

    engines = [("EXP", None), ("BASE", "fa")]  # EXP uses ckpt (language_id=None); BASE stock multilingual fa
    for eng, lang in engines:
        try:
            model = load_engine(eng)
        except Exception as e:
            log(eng, "LOAD FAILED", type(e).__name__, str(e)[:200])
            manifest["results"].append({"engine": eng, "status": f"LOAD FAILED {type(e).__name__}: {str(e)[:200]}"})
            continue
        for ref in male_refs:
            for line_id, text, exagg in LINES:
                for seed in SEEDS:
                    fname = f"{eng}_{ref['short']}_{line_id}_s{seed}.wav"
                    rec = {"file": fname, "engine": eng, "language_id": lang, "ref": ref["short"],
                           "ref_hf_file": ref["hf_file"], "line": line_id, "text": text,
                           "exaggeration": exagg, "cfg": CFG, "temperature": TEMP, "seed": seed}
                    try:
                        arr, gen_s = generate(model, text, ref["path"], lang, exagg, seed)
                        save_wav_normalized(arr, OUT / fname)
                        st = wav_stats(OUT / fname); st.update(f0_stats(OUT / fname))
                        rec.update({"status": "ok", "gen_seconds": gen_s, "metrics": st, "score": composite(st)})
                        log(fname, st, "score", rec["score"])
                    except Exception as e:
                        rec.update({"status": f"FAILED {type(e).__name__}: {str(e)[:220]}"})
                        log(fname, "FAILED", type(e).__name__, str(e)[:180])
                    manifest["results"].append(rec)
                    (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
        del model
        gc.collect()

    manifest["total_seconds"] = round(time.time() - t_start, 1)
    (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")

    L = ["# Round 3 — voice hunt (engine x ref x seed), real audio",
         "",
         "Rounds 1-2 were rejected by ear. This grid changes engine, reference and seed — user picks by listening.",
         "EXP = Persian-Expressive fine-tune ckpt. BASE = stock Chatterbox Multilingual, language_id=fa.",
         "All outputs peak-normalized to 0.95. Score is a rough expressiveness proxy ONLY — ears decide.",
         ""]
    L.append("## Repo refs discovered")
    for r in all_refs:
        L.append(f"- {r['hf_file']} — F0 {r['f0'].get('f0_median_hz')} Hz, dur {r['stats'].get('duration_s')}s, "
                 f"RMS {r['stats'].get('rms_db')} dB, logRMS-std {r['stats'].get('logrms_std')} — male_candidate={r['male_candidate']}")
    L.append("")
    ok = [r for r in manifest["results"] if r.get("status") == "ok"]
    for line_id in ("goal", "surprise", "anger"):
        L.append(f"## {line_id}")
        L.append("| file | eng | ref | seed | dur | RMS dB | logRMS-std | F0 | IQR% | score |")
        L.append("|---|---|---|---|---|---|---|---|---|---|")
        rows = sorted([r for r in ok if r["line"] == line_id], key=lambda r: -r["score"])
        for r in rows:
            m = r["metrics"]
            L.append(f"| {r['file']} | {r['engine']} | {r['ref']} | {r['seed']} | {m.get('duration_s')} | "
                     f"{m.get('rms_db')} | {m.get('logrms_std')} | {m.get('f0_median_hz')} | {m.get('f0_iqr_pct')} | {r['score']} |")
        if rows:
            L.append(f"Top by score: {rows[0]['file']} — but pick by ear.")
        L.append("")
    failed = [r for r in manifest["results"] if r.get("status") != "ok"]
    if failed:
        L.append("## Failed jobs")
        for r in failed:
            L.append(f"- {r.get('file') or r.get('engine')}: {str(r.get('status'))[:160]}")
        L.append("")
    L.append(f"Total runtime: {manifest['total_seconds']}s")
    (OUT / "HUNT_REPORT.md").write_text("\n".join(L), encoding="utf-8")
    log("done. ok:", len(ok), "failed:", len(failed), "total:", manifest["total_seconds"])


if __name__ == "__main__":
    main()
