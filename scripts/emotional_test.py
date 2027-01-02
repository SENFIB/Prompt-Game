#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FC27 Persian emotional TTS test (real audio, GitHub Actions CPU runner).

Goal: prove/disprove that emotion-matched reference recordings (ShEMO dataset)
improve the *felt* expressiveness of Chatterbox Persian Expressive output,
compared with the plain baseline (no reference).

Method per emotion (same text, same seed):
  A = baseline: no reference, exaggeration mid, cfg 0.5, temp 0.6
  B = emotion reference: male ShEMO clip of the SAME emotion as audio_prompt,
      exaggeration high, cfg 0.5, temp 0.6
  C = best combo: emotion reference + exaggeration high + cfg 0.35 + temp 0.8
Plus: female-reference happiness (voice variety check), a fixed male
character reference (identity-preservation check across emotions), and a
neutral control.

Every generated WAV is measured (duration, RMS, peak, energy dynamics,
F0 median/variability via librosa.yin). The comparison report is written
from those numbers - no claim without audio.

Datasets are downloaded at runtime into the runner workspace only.
No dataset audio is committed or redistributed. ShEMO license note:
no LICENSE file in repo; paper states free for academic use.
Generated test WAVs + manifests + report are committed back to the branch
by the workflow (folder: emotional_results/).
"""
import json, math, os, re, sys, time, traceback, urllib.request, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "work" / "emotional_test"
OUT = ROOT / "emotional_results"
WORK.mkdir(parents=True, exist_ok=True)
OUT.mkdir(parents=True, exist_ok=True)
SR = 24000

EMOJI = {"H": "happiness", "A": "anger", "S": "sadness", "F": "fear", "W": "surprise", "N": "neutral"}
LINES = [
    # key, emotion letter, name, persian text, exagg A, exagg B/C
    ("goal",   "H", "گل! چه شوتی زد! استادیوم منفجر شد!",          0.55, 0.70),
    ("anger",  "A", "این خطا چیه آخه؟! داور باید کارت قرمز نشون می‌داد!", 0.55, 0.70),
    ("sad",    "S", "حیف... این فرصت طلایی از دست رفت.",            0.45, 0.55),
    ("fear",   "F", "نه نه نه... توپ داره میره سمت دروازه... خدایا کمک کن!", 0.55, 0.68),
    ("surprise","W","چی؟! این توپ چطور مستقیم رفت توی دروازه؟!",     0.55, 0.68),
    ("neutral","N", "وضعیت بازی همچنان بدون گل باقی مونده.",        0.45, 0.45),
]
SHEMO_URLS = {
    "female": [
        "https://github.com/mansourehk/ShEMO/raw/master/female.zip",
        "https://github.com/pariajm/sharif-emotional-speech-database/raw/master/female.zip",
    ],
    "male": [
        "https://github.com/mansourehk/ShEMO/raw/master/male.zip",
        "https://github.com/pariajm/sharif-emotional-speech-database/raw/master/male.zip",
    ],
}
NAME_RE = re.compile(r"([MF])(\d{2})([AHFNWS])(\d{2})\.wav$", re.I)


def log(*a):
    print(*a, flush=True)


def download(urls, dest: Path):
    if dest.exists() and dest.stat().st_size > 1000000:
        log(f"already downloaded {dest.name} {dest.stat().st_size/1e6:.0f}MB")
        return True
    for u in urls:
        try:
            log("downloading", u)
            req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=120) as r, open(dest, "wb") as f:
                while True:
                    chunk = r.read(1 << 20)
                    if not chunk:
                        break
                    f.write(chunk)
            if dest.stat().st_size > 1000000:
                log(f"ok {dest.name} {dest.stat().st_size/1e6:.0f}MB")
                return True
        except Exception as e:
            log("download failed:", u, type(e).__name__, str(e)[:200])
    return False


def wav_stats(path):
    """duration, rms_db, peak, log-RMS dynamics from a wav file (any sr)."""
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
    """Median F0 + variability (IQR/median) with librosa.yin on voiced frames."""
    try:
        import librosa, numpy as np, soundfile as sf
        y, sr = sf.read(str(path), dtype="float32", always_2d=False)
        if y.ndim > 1:
            y = y.mean(axis=1)
        if len(y) < sr // 2:
            return {}
        f0 = librosa.yin(y, fmin=50, fmax=500, sr=sr, frame_length=2048)
        # voiced gate: frame energy above -40dB of max frame energy
        frame = 512
        n = len(y) // frame
        if n < 4:
            return {}
        fr = y[: n * frame].reshape(n, frame)
        e = np.sqrt(np.mean(fr ** 2, axis=1) + 1e-12)
        gate = e.max() * 0.1
        # yin hop is 512 by default -> approx align
        m = min(len(f0), len(e))
        f0v = f0[:m][e[:m] > gate]
        f0v = f0v[(f0v > 50) & (f0v < 500)]
        if len(f0v) < 8:
            return {}
        med = float(np.median(f0v))
        iqr = float(np.percentile(f0v, 75) - np.percentile(f0v, 25))
        return {"f0_median_hz": round(med, 1),
                "f0_iqr_pct": round(100.0 * iqr / med, 1) if med else 0.0,
                "f0_std_hz": round(float(np.std(f0v)), 1)}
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


def select_shemo_refs(inspection):
    """Download ShEMO zips, inventory labels, pick best male(+female H/A) refs."""
    refs = {}  # (gender, emotion_letter) -> {file24k, original_name, stats}
    pool = WORK / "shemo_pool"; pool.mkdir(exist_ok=True)
    sel_dir = WORK / "refs_selected"; sel_dir.mkdir(exist_ok=True)
    for gender, urls in SHEMO_URLS.items():
        zpath = WORK / f"shemo_{gender}.zip"
        if not download(urls, zpath):
            inspection[gender] = {"error": "download failed", "urls_tried": urls}
            continue
        try:
            zf = zipfile.ZipFile(zpath)
        except Exception as e:
            inspection[gender] = {"error": f"bad zip: {e}"}
            continue
        names = [n for n in zf.namelist() if n.lower().endswith(".wav")]
        by_emo = {}
        speakers = set()
        for n in names:
            m = NAME_RE.search(n)
            if not m:
                continue
            g, spk, emo, utt = m.group(1).upper(), m.group(2), m.group(3).upper(), m.group(4)
            speakers.add(spk)
            by_emo.setdefault(emo, []).append(n)
        inspection[gender] = {
            "zip": zpath.name, "zip_mb": round(zpath.stat().st_size / 1e6, 1),
            "wav_files": len(names), "labelled_files": sum(len(v) for v in by_emo.values()),
            "speakers": len(speakers),
            "per_emotion": {EMOJI.get(k, k): len(v) for k, v in sorted(by_emo.items())},
        }
        log("ShEMO", gender, inspection[gender])
        want_emotions = list("HASFWN") if gender == "male" else ["H", "A"]
        for emo in want_emotions:
            cands = sorted(by_emo.get(emo, []))[:60]
            best = None
            for n in cands:
                base = os.path.basename(n)
                dest = pool / base
                if not dest.exists():
                    try:
                        with zf.open(n) as src, open(dest, "wb") as fh:
                            fh.write(src.read())
                    except Exception:
                        continue
                try:
                    st = wav_stats(dest)
                except Exception:
                    continue
                if not (2.0 <= st["duration_s"] <= 8.0):
                    continue
                if st["rms_db"] < -35 or st["peak"] > 0.995 or st["peak"] < 0.05:
                    continue
                score = st["logrms_std"] - 0.02 * abs(st["duration_s"] - 4.0)
                if best is None or score > best[0]:
                    best = (score, base, dest, st)
            if best:
                score, base, src, st = best
                out24 = sel_dir / f"ref_{gender}_{EMOJI[emo]}.wav"
                convert24k(src, out24)
                refs[(gender, emo)] = {"file24k": str(out24), "original_name": base,
                                       "stats": wav_stats(out24), "score": round(score, 4)}
                log("REF", gender, emo, base, refs[(gender, emo)]["stats"])
        zf.close()
    return refs


def inspect_hf_sharif():
    info = {"repo": "pariajm/sharif_emotional_speech_dataset"}
    try:
        from huggingface_hub import HfApi
        api = HfApi()
        files = api.list_repo_files(info["repo"], repo_type="dataset")
        info["file_count"] = len(files)
        info["sample_files"] = files[:30]
        exts = {}
        for f in files:
            e = f.rsplit(".", 1)[-1].lower() if "." in f else "?"
            exts[e] = exts.get(e, 0) + 1
        info["extensions"] = exts
    except Exception as e:
        info["error"] = f"{type(e).__name__}: {str(e)[:300]}"
    return info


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


def get_char_refs():
    """Male character reference from the checkpoint repo's samples (if present)."""
    out = {}
    try:
        from huggingface_hub import HfApi, hf_hub_download
        files = HfApi().list_repo_files("ramin-mahmoodi/Chatterbox-Persian-Expressive")
        wavish = [f for f in files if f.lower().endswith(".wav")]
        log("checkpoint repo audio files:", wavish[:20])
        for tag, needle in [("male_char", "medghalchi"), ("female_char", "shokoofandeh")]:
            hit = next((f for f in wavish if needle in f.lower()), None)
            if hit:
                p = hf_hub_download(repo_id="ramin-mahmoodi/Chatterbox-Persian-Expressive", filename=hit)
                out[tag] = {"hf_file": hit, "path": p, "stats": wav_stats(Path(p))}
    except Exception as e:
        log("char ref fetch failed:", type(e).__name__, str(e)[:200])
    return out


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


def save_wav(arr, path):
    import numpy as np, soundfile as sf
    arr = np.clip(np.asarray(arr, dtype=np.float32).reshape(-1), -1.0, 1.0)
    sf.write(str(path), arr, SR, subtype="PCM_16")
    return path


def main():
    manifest = {"engine": "Chatterbox Persian Expressive (ramin-mahmoodi t3_fa_expressive.safetensors on ResembleAI/chatterbox base)",
                "device": "cpu", "seed": 42, "dataset_inspection": {}, "hf_sharif_inspection": {}, "results": []}
    log("== inspecting HF sharif dataset ==")
    manifest["hf_sharif_inspection"] = inspect_hf_sharif()
    log(json.dumps(manifest["hf_sharif_inspection"], ensure_ascii=False)[:800])
    log("== downloading + selecting ShEMO refs ==")
    refs = select_shemo_refs(manifest["dataset_inspection"])
    manifest["selected_refs"] = {f"{g}_{EMOJI[e]}": {k: v for k, v in r.items() if k != "file24k"}
                                 for (g, e), r in refs.items()}
    log("== loading Chatterbox (base + fa T3 strict) ==")
    model, load_s = load_model()
    manifest["load_seconds"] = round(load_s, 1)
    manifest["sample_rate"] = int(getattr(model, "sr", SR))
    char_refs = get_char_refs()
    manifest["character_refs"] = char_refs

    def run(tag, text, ref_path, exagg, cfg, temp, meta):
        out_path = OUT / f"{tag}.wav"
        arr, gen_s, kw = generate(model, text, ref_path, exagg, cfg, temp)
        save_wav(arr, out_path)
        st = wav_stats(out_path); st.update(f0_stats(out_path))
        valid = st["duration_s"] > 0.5 and st["rms"] > 0.005
        row = {"tag": tag, "file": out_path.name, "text": text,
               "method": meta, "params": {"exaggeration": exagg, "cfg_weight": cfg, "temperature": temp},
               "gen_seconds": round(gen_s, 1), "valid": bool(valid), **st}
        manifest["results"].append(row)
        log(f"[{tag}] {gen_s:.0f}s dur={st['duration_s']}s rms={st['rms']} f0med={st.get('f0_median_hz')} f0iqr%={st.get('f0_iqr_pct')} dyn={st['logrms_std']} valid={valid}")
        return row

    for key, emo, text, exA, exBC in LINES:
        emo_name = EMOJI[emo]
        male_ref = refs.get(("male", emo))
        run(f"{key}_A_baseline", text, None, exA, 0.5, 0.6,
            {"emotion": emo_name, "method": "A baseline (no ref)"})
        if male_ref:
            if key == "neutral":
                run(f"{key}_B_emoref", text, male_ref["file24k"], exBC, 0.5, 0.6,
                    {"emotion": emo_name, "method": "B neutral-ref (control)",
                     "ref": male_ref["original_name"]})
            else:
                run(f"{key}_B_emoref", text, male_ref["file24k"], exBC, 0.5, 0.6,
                    {"emotion": emo_name, "method": "B emotion-ref (ShEMO male)",
                     "ref": male_ref["original_name"]})
                run(f"{key}_C_best", text, male_ref["file24k"], exBC, 0.35, 0.8,
                    {"emotion": emo_name, "method": "C best combo (emotion-ref + cfg0.35 + temp0.8)",
                     "ref": male_ref["original_name"]})
        else:
            log(f"no male ref for {emo_name}; B/C skipped")

    fem_h = refs.get(("female", "H"))
    goal_text = LINES[0][2]
    if fem_h:
        run("goal_B_female_emoref", goal_text, fem_h["file24k"], 0.70, 0.5, 0.6,
            {"emotion": "happiness", "method": "B emotion-ref female (voice variety)",
             "ref": fem_h["original_name"]})

    mc = char_refs.get("male_char", {})
    if mc.get("path"):
        run("char_male_happy", goal_text, mc["path"], 0.70, 0.5, 0.6,
            {"emotion": "happiness", "method": "D character ref (identity test)", "ref": mc["hf_file"]})
        sad_text = next(t for k, e, t, a, b in LINES if k == "sad")
        run("char_male_sad", sad_text, mc["path"], 0.50, 0.5, 0.6,
            {"emotion": "sadness", "method": "D character ref (identity test)", "ref": mc["hf_file"]})

    with open(OUT / "manifest.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=1)

    # ---- comparison report (numbers first, honest wording) ----
    by_tag = {r["tag"]: r for r in manifest["results"]}
    lines = []
    lines.append("# Chatterbox Persian — emotional reference A/B/C test (real audio)\n")
    lines.append("Same text + same seed per emotion. A=baseline(no ref) B=ShEMO emotion-ref "
                 "C=emotion-ref+best params. Metrics: logRMS-std and F0-IQR% measure expressiveness "
                 "(prosody/energy variation); higher = more expressive delivery.\n")
    lines.append("| emotion | method | dur(s) | RMS | peak | logRMS-std | F0 med | F0 IQR% | gen(s) |")
    lines.append("|---|---|---|---|---|---|---|---|---|")
    for r in manifest["results"]:
        lines.append(f"| {r.get('method',{}).get('emotion','-')} | {r['tag']} | {r['duration_s']} | {r['rms']} | {r['peak']} | {r['logrms_std']} | {r.get('f0_median_hz','-')} | {r.get('f0_iqr_pct','-')} | {r['gen_seconds']} |")
    lines.append("\n## A vs B vs C expressiveness change (per emotion)\n")
    for key, emo, *_ in LINES:
        emo_name = EMOJI[emo]
        a, b, c = by_tag.get(f"{key}_A_baseline"), by_tag.get(f"{key}_B_emoref"), by_tag.get(f"{key}_C_best")
        if a and b:
            def pct(x, y, f):
                return f"{100.0*(y[f]-x[f])/x[f]:+.0f}%" if x.get(f) and y.get(f) else "-"
            msg = (f"- **{emo_name}**: B vs A logRMS-std {pct(a,b,'logrms_std')}, "
                   f"F0-IQR {pct(a,b,'f0_iqr_pct')}, RMS {pct(a,b,'rms')}")
            if c:
                msg += (f" | C vs A logRMS-std {pct(a,c,'logrms_std')}, "
                        f"F0-IQR {pct(a,c,'f0_iqr_pct')}, RMS {pct(a,c,'rms')}")
            lines.append(msg)
    lines.append("\n## Dataset inspection (ShEMO)\n")
    lines.append("```json\n" + json.dumps(manifest["dataset_inspection"], ensure_ascii=False, indent=1) + "\n```")
    lines.append("\nHF sharif_emotional_speech_dataset inspection:\n")
    lines.append("```json\n" + json.dumps(manifest["hf_sharif_inspection"], ensure_ascii=False, indent=1)[:2000] + "\n```")
    lines.append("\n## Selected reference clips (ShEMO filenames; audio NOT redistributed)\n")
    for k, v in manifest["selected_refs"].items():
        lines.append(f"- {k}: `{v['original_name']}` stats={v['stats']}")
    lines.append("\n## Limitations\n"
                 "- ShEMO clips are radio-play excerpts (semi-natural); a clip may contain "
                 "background/noise or another speaker - selection scored duration/loudness/dynamics only.\n"
                 "- Emotion reference changes voice identity to the dataset speaker; it is NOT the "
                 "same character voice. Character-preservation is tested separately (char_male_*).\n"
                 "- F0/logRMS metrics quantify prosody/energy variation; the final judge of 'feeling' "
                 "is listening to the WAVs.\n"
                 "- ShEMO: no LICENSE file in repo; paper states free for academic use. "
                 "Dataset audio was used only as transient conditioning input on the runner and is not included here.\n")
    (OUT / "COMPARISON_REPORT.md").write_text("\n".join(lines), encoding="utf-8")
    ok = sum(1 for r in manifest["results"] if r["valid"])
    log(f"DONE valid={ok}/{len(manifest['results'])} -> {OUT}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        traceback.print_exc()
        # still try to commit whatever exists
        sys.exit(1)
