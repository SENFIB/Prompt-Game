#!/usr/bin/env python3
"""EVC pipeline STAGE 2: emotional conversion with Vevo-Style (Amphion/Vevo).

Stage 1 neutral WAVs (Microsoft Edge Farid/Dilara) are converted with
  inference_pipeline.inference_ar_and_fm(
      src_wav_path=<stage1 wav>, src_text=None,
      style_ref_wav_path=<emotional style reference>,
      timbre_ref_wav_path=<stage1 wav itself>)      <-- identity = source voice
Emotion style refs are picked from ShEMO (Persian acted emotion clips) by
acoustic score, per emotion + gender pool. ShEMO audio is transient conditioning
only: never committed, never uploaded; only filenames are recorded.

Validation per conversion:
  - faster-whisper (fa) ASR transcript + token F1 vs intended text (words preserved?)
  - ECAPA speaker-embedding cosine similarity vs stage-1 source (identity preserved?)
  - prosody metrics (duration ratio, F0 median/IQR, energy dynamics)

Outputs: edge_evc_results/stage2/*.wav, comparison_all_emotions.wav,
         edge_evc_results/manifest.json, edge_evc_results/EDGE_STAGE2_METRICS.md
"""
import io, json, math, os, re, subprocess, sys, time, zipfile
from pathlib import Path

SR = 24000
ROOT = Path.cwd().resolve()
WORK = ROOT / "edge_evc_results" / "work"
S1 = ROOT / "edge_evc_results" / "stage1"
OUT = ROOT / "edge_evc_results" / "stage2"
WORK.mkdir(parents=True, exist_ok=True); OUT.mkdir(parents=True, exist_ok=True)
AMPHION = WORK / "Amphion"

SHEMO_URLS = {
    "M": "https://github.com/mansourehk/ShEMO/raw/master/male.zip",
    "F": "https://github.com/mansourehk/ShEMO/raw/master/female.zip",
}
RE_NAME = re.compile(r"([MF])(\d{2})([AHFNWS])(\d{2})\.wav", re.I)
# target emotion -> (ShEMO code, pick-rank slot). Distinct clips per slot.
MAIN_TARGETS = [
    ("anger", "A", 0), ("extreme_anger", "A", 1), ("urgent_aggressive", "A", 2),
    ("happiness", "H", 0), ("excitement", "H", 1),
    ("fear", "F", 0), ("anxiety_panic", "F", 1),
    ("sadness", "S", 0), ("surprise", "W", 0), ("confidence", "N", 0),
]
FEM_TARGETS = [("anger", "A", 0), ("happiness", "H", 0)]
COMPARE_ORDER = ["neutral", "anger", "extreme_anger", "happiness", "excitement",
                 "fear", "anxiety_panic", "sadness", "surprise", "confidence", "urgent_aggressive"]


def log(*a):
    print("[evc-s2]", *a, flush=True)


def stats_arr(y, sr):
    import numpy as np
    y = np.asarray(y, dtype=np.float32).reshape(-1)
    dur = len(y) / sr
    rms = float(np.sqrt(np.mean(y ** 2))) if len(y) else 0.0
    frame = max(1, int(sr * 0.025))
    nfr = len(y) // frame
    if nfr > 4:
        fr = y[: nfr * frame].reshape(nfr, frame)
        fr_rms = np.sqrt(np.mean(fr ** 2, axis=1) + 1e-12)
        dyn = float(np.std(np.log(fr_rms + 1e-9)))
    else:
        dyn = 0.0
    return {"duration_s": round(dur, 3), "rms_db": round(20 * math.log10(rms + 1e-12), 1),
            "logrms_std": round(dyn, 4)}


def f0_arr(y, sr):
    try:
        import librosa, numpy as np
        y = np.asarray(y, dtype=np.float32).reshape(-1)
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
    except Exception:
        return {}


def load24k(path):
    import numpy as np, soundfile as sf
    y, sr = sf.read(str(path), dtype="float32", always_2d=False)
    if y.ndim > 1:
        y = y.mean(axis=1)
    if sr != SR:
        from scipy.signal import resample_poly
        g = math.gcd(sr, SR)
        y = resample_poly(y, SR // g, sr // g).astype(np.float32)
    return y


def save_norm(y, path):
    import numpy as np, soundfile as sf
    y = np.clip(np.asarray(y, dtype=np.float32).reshape(-1), -1.0, 1.0)
    peak = float(np.max(np.abs(y))) if len(y) else 0.0
    if peak > 1e-6:
        y = y * (0.95 / peak)
    sf.write(str(path), y, SR, subtype="PCM_16")
    return y


# --------------------------------------------------------------- style refs
def pick_style_refs():
    import requests, numpy as np, soundfile as sf
    refs = {}  # (gender, code) -> ranked list of (score, zip_path, name, bytes)
    for gender, url in SHEMO_URLS.items():
        zp = WORK / f"shemo_{gender}.zip"
        if not zp.exists():
            log("downloading ShEMO", gender, "...")
            r = requests.get(url, timeout=900, stream=True); r.raise_for_status()
            with open(zp, "wb") as f:
                for ch in r.iter_content(1 << 20):
                    f.write(ch)
        with zipfile.ZipFile(zp) as z:
            for name in z.namelist():
                m = RE_NAME.search(name)
                if not m or not name.lower().endswith(".wav"):
                    continue
                g, code = m.group(1).upper(), m.group(3).upper()
                if g != gender:
                    continue
                try:
                    y, sr = sf.read(io.BytesIO(z.read(name)), dtype="float32", always_2d=False)
                except Exception:
                    continue
                if y.ndim > 1:
                    y = y.mean(axis=1)
                dur = len(y) / sr
                if not (2.0 <= dur <= 5.0):
                    continue
                rms = float(np.sqrt(np.mean(y ** 2)) + 1e-12)
                rms_db = 20 * math.log10(rms)
                if rms_db < -30:
                    continue
                st = stats_arr(y, sr)
                score = st["logrms_std"] + 0.05 * rms_db
                refs.setdefault((gender, code), []).append(
                    {"score": score, "zip": name, "stats": st, "gender": gender, "code": code,
                     "_y": y, "_sr": sr})
    for k in refs:
        refs[k].sort(key=lambda r: -r["score"])
    chosen = {}
    def take(gender, code, slot, target):
        lst = refs.get((gender, code), [])
        if slot >= len(lst):
            return None
        r = lst[slot]
        out = WORK / f"style_{target}_{gender}.wav"
        y = r["_y"]
        if r["_sr"] != SR:
            from scipy.signal import resample_poly
            g = math.gcd(r["_sr"], SR)
            y = resample_poly(y, SR // g, r["_sr"] // g).astype("float32")
        sf.write(str(out), np.clip(y, -1, 1), SR, subtype="PCM_16")
        return {"target": target, "gender": gender, "code": code, "shemo_file": Path(r["zip"]).name,
                "path": str(out), "stats": r["stats"]}
    for target, code, slot in MAIN_TARGETS:
        c = take("M", code, slot, target)
        if c: chosen[("MAIN", target)] = c
    for target, code, slot in FEM_TARGETS:
        c = take("F", code, slot, target)
        if c: chosen[("FEM", target)] = c
    for c in chosen.values():
        for k in ("_y", "_sr"):
            c.pop(k, None)
    log("style refs chosen:", {str(k): v["shemo_file"] for k, v in chosen.items()})
    return chosen


# ------------------------------------------------------------------- Vevo
def load_vevo():
    if not AMPHION.exists():
        subprocess.run(["git", "clone", "--depth", "1", "https://github.com/open-mmlab/Amphion.git", str(AMPHION)],
                       check=True, capture_output=True, text=True, timeout=900)
    os.chdir(AMPHION)
    sys.path.insert(0, str(AMPHION))
    import torch
    import torch.jit._script  # fully initialise torch.jit before Amphion imports (some dep pre-registers a partial torch.jit in sys.modules)
    log("torch file:", getattr(torch, "__file__", "?"), "| jit.script:", hasattr(torch.jit, "script"))
    if not hasattr(torch.jit, "script"):
        from torch.jit._script import script as _jit_script
        torch.jit.script = _jit_script
        log("patched torch.jit.script")
    import transformers
    log("transformers version:", transformers.__version__, "from:", getattr(transformers, "__file__", "?"))
    import inspect as _insp
    from transformers.models.llama.modeling_llama import LlamaRotaryEmbedding as _LRE
    log("LlamaRotaryEmbedding sig:", str(_insp.signature(_LRE.__init__))[:160])
    from huggingface_hub import snapshot_download
    from models.vc.vevo.vevo_utils import VevoInferencePipeline, save_audio

    device = torch.device("cpu")
    def snap(patterns):
        return snapshot_download(repo_id="amphion/Vevo", repo_type="model",
                                 cache_dir=str(AMPHION / "ckpts" / "Vevo"), allow_patterns=patterns)
    d = snap(["tokenizer/vq32/*"])
    ct = os.path.join(d, "tokenizer/vq32/hubert_large_l18_c32.pkl")
    d = snap(["tokenizer/vq8192/*"])
    cst = os.path.join(d, "tokenizer/vq8192")
    d = snap(["contentstyle_modeling/Vq32ToVq8192/*"])
    ar_ck = os.path.join(d, "contentstyle_modeling/Vq32ToVq8192")
    d = snap(["acoustic_modeling/Vq8192ToMels/*"])
    fmt_ck = os.path.join(d, "acoustic_modeling/Vq8192ToMels")
    d = snap(["acoustic_modeling/Vocoder/*"])
    voc_ck = os.path.join(d, "acoustic_modeling/Vocoder")
    pipe = VevoInferencePipeline(
        content_tokenizer_ckpt_path=ct,
        content_style_tokenizer_ckpt_path=cst,
        ar_cfg_path="./models/vc/vevo/config/Vq32ToVq8192.json",
        ar_ckpt_path=ar_ck,
        fmt_cfg_path="./models/vc/vevo/config/Vq8192ToMels.json",
        fmt_ckpt_path=fmt_ck,
        vocoder_cfg_path="./models/vc/vevo/config/Vocoder.json",
        vocoder_ckpt_path=voc_ck,
        device=device,
    )
    return pipe, save_audio


def convert(pipe, save_audio, src_wav, style_wav, out_path):
    gen = pipe.inference_ar_and_fm(
        src_wav_path=str(src_wav), src_text=None,
        style_ref_wav_path=str(style_wav),
        timbre_ref_wav_path=str(src_wav),
    )
    # Amphion save_audio relies on torchaudio.save (broken in the latest
    # torchaudio without TorchCodec) -> write via soundfile ourselves.
    import numpy as np, soundfile as sf
    if hasattr(gen, "detach"):
        y = gen.detach().cpu().float().numpy()
    else:
        y = np.asarray(gen)
    y = np.squeeze(y)
    if y.ndim > 1:
        y = y[0] if y.shape[0] <= 2 and y.shape[-1] > 2 else y.reshape(-1)
    y = np.asarray(y, dtype=np.float32).reshape(-1)
    return save_norm(y, out_path)


# -------------------------------------------------------------- validation
def norm_fa(s):
    s = (s or "").replace("ي", "ی").replace("ك", "ک").replace("ۀ", "ه").replace("ة", "ه")
    s = re.sub(r"[^\w\s]", " ", s, flags=re.UNICODE)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def token_f1(ref_text, hyp_text):
    r = norm_fa(ref_text).split(); h = norm_fa(hyp_text).split()
    if not r or not h:
        return 0.0, r, h
    from collections import Counter
    inter = sum((Counter(r) & Counter(h)).values())
    p = inter / len(h); rec = inter / len(r)
    f1 = 2 * p * rec / (p + rec) if (p + rec) else 0.0
    return round(f1, 3), r, h


def main_inner():
    t_start = time.time()
    manifest = {"stage": 2, "stage2_engine": "Vevo-Style (Amphion/Vevo, CC-BY-NC-4.0 weights)",
                "method": "inference_ar_and_fm(src=stage1 wav, style_ref=ShEMO emotion clip, timbre_ref=stage1 wav itself)",
                "results": [], "errors": []}
    s1man = json.loads((S1 / "manifest_part.json").read_text(encoding="utf-8"))
    texts = {r["character"]: r["text"] for r in s1man["results"]}
    srcs = {"MAIN": S1 / "MAIN_neutral.wav", "FEM": S1 / "FEM_neutral.wav"}
    src_stats = {}
    for c, p in srcs.items():
        if p.exists():
            y = load24k(p)
            src_stats[c] = {**stats_arr(y, SR), **f0_arr(y, SR)}
    manifest["stage1"] = {"texts": texts, "metrics": src_stats}
    (ROOT / "edge_evc_results" / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")

    style_refs = pick_style_refs()
    manifest["style_refs"] = {f"{k[0]}:{k[1]}": {kk: vv for kk, vv in v.items() if kk != "path"}
                              for k, v in style_refs.items()}
    pipe, save_audio = load_vevo()
    log("Vevo pipeline loaded")

    jobs = [("MAIN", t) for t, _, _ in MAIN_TARGETS] + [("FEM", t) for t, _, _ in FEM_TARGETS]
    for char, target in jobs:
        fname = f"{char}_{target}.wav"
        ref = style_refs.get((char, target))
        rec = {"file": fname, "character": char, "target_emotion": target,
               "style_ref_shemo": ref["shemo_file"] if ref else None}
        if ref is None or not srcs[char].exists():
            rec["status"] = "SKIPPED (missing ref/source)"
            manifest["results"].append(rec); continue
        try:
            t0 = time.time()
            y = convert(pipe, save_audio, srcs[char], ref["path"], OUT / fname)
            st = {**stats_arr(y, SR), **f0_arr(y, SR)}
            dur_ratio = round(st["duration_s"] / src_stats[char]["duration_s"], 3) if char in src_stats and src_stats[char].get("duration_s") else None
            rec.update({"status": "ok", "gen_seconds": round(time.time() - t0, 1),
                        "metrics": st, "duration_ratio_vs_src": dur_ratio})
            log(fname, st, "dur_ratio", dur_ratio)
        except Exception as e:
            import traceback
            rec.update({"status": f"FAILED {type(e).__name__}: {str(e)[:240]}",
                        "traceback_tail": traceback.format_exc()[-1500:]})
            log(fname, "FAILED", type(e).__name__, str(e)[:220])
        manifest["results"].append(rec)
        (ROOT / "edge_evc_results" / "manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")

    # ---- validation: ASR intelligibility + speaker similarity
    try:
        from faster_whisper import WhisperModel
        wm = WhisperModel("small", device="cpu", compute_type="int8")
        def asr(p):
            segs, _ = wm.transcribe(str(p), language="fa", beam_size=5, vad_filter=True)
            return "".join(s.text for s in segs).strip()
        for rec in manifest["results"]:
            if rec.get("status") != "ok":
                continue
            p = OUT / rec["file"]
            tr = asr(p)
            f1, _, _ = token_f1(texts[rec["character"]], tr)
            rec["asr_transcript"] = tr
            rec["asr_token_f1_vs_intended"] = f1
            log(rec["file"], "ASR F1", f1, "::", tr[:60])
    except Exception as e:
        manifest["errors"].append({"stage": "asr", "error": f"{type(e).__name__}: {str(e)[:200]}"})
        log("ASR validation failed:", type(e).__name__, str(e)[:200])

    try:
        import torch, torchaudio
        from speechbrain.pretrained import EncoderClassifier
        clf = EncoderClassifier.from_hparams(source="speechbrain/spkrec-ecapa-voxceleb",
                                             savedir=str(WORK / "ecapa"))
        def emb(p):
            import soundfile as sf
            y_np, sr = sf.read(str(p), dtype="float32", always_2d=False)
            if y_np.ndim > 1:
                y_np = y_np.mean(axis=1)
            y = torch.from_numpy(y_np).unsqueeze(0)
            if sr != 16000:
                y = torchaudio.functional.resample(y, sr, 16000)
            with torch.no_grad():
                return clf.encode_batch(y).squeeze().cpu().numpy()
        src_emb = {c: emb(p) for c, p in srcs.items() if p.exists()}
        for rec in manifest["results"]:
            if rec.get("status") != "ok":
                continue
            e = emb(OUT / rec["file"]); s = src_emb[rec["character"]]
            cos = float(np_dot(e, s))
            rec["speaker_cosine_vs_stage1"] = round(cos, 4)
            log(rec["file"], "SECS", round(cos, 4))
    except Exception as e:
        import traceback
        manifest["errors"].append({"stage": "speaker_sim", "error": f"{type(e).__name__}: {str(e)[:200]}",
                                   "traceback_tail": traceback.format_exc()[-800:]})
        log("speaker similarity failed:", type(e).__name__, str(e)[:200])

    # ---- comparison WAV (MAIN: original + emotions in sequence)
    try:
        import numpy as np, soundfile as sf
        seq = []
        order = []
        if srcs["MAIN"].exists():
            seq.append(load24k(srcs["MAIN"])); order.append("neutral(original)")
        by_target = {r["target_emotion"]: r for r in manifest["results"]
                     if r["character"] == "MAIN" and r.get("status") == "ok"}
        for t in COMPARE_ORDER[1:]:
            r = by_target.get(t)
            if r:
                seq.append(load24k(OUT / r["file"])); order.append(t)
        gap = np.zeros(int(0.5 * SR), dtype=np.float32)
        parts = []
        for i, y in enumerate(seq):
            if i:
                parts.append(gap)
            parts.append(y)
        comp = np.concatenate(parts) if parts else np.zeros(0, dtype=np.float32)
        peak = float(np.max(np.abs(comp))) if len(comp) else 0.0
        if peak > 1e-6:
            comp = comp * (0.95 / peak)
        sf.write(str(ROOT / "edge_evc_results" / "comparison_all_emotions.wav"), comp, SR, subtype="PCM_16")
        manifest["comparison_order"] = order
        log("comparison wav:", order, "dur", round(len(comp) / SR, 2))
    except Exception as e:
        manifest["errors"].append({"stage": "comparison", "error": f"{type(e).__name__}: {str(e)[:200]}"})

    manifest["total_seconds"] = round(time.time() - t_start, 1)
    (ROOT / "edge_evc_results" / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")

    L = ["# Stage 2 metrics — Vevo-Style emotion conversion of Stage-1 Edge WAVs", "",
         "| file | target | dur(s) | dur_ratio | RMS dB | logRMS-std | F0 | F0 IQR% | ASR F1 | SECS | gen(s) |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in manifest["results"]:
        if r.get("status") == "ok":
            m = r["metrics"]
            L.append(f"| {r['file']} | {r['target_emotion']} | {m.get('duration_s')} | {r.get('duration_ratio_vs_src')} | "
                     f"{m.get('rms_db')} | {m.get('logrms_std')} | {m.get('f0_median_hz')} | {m.get('f0_iqr_pct')} | "
                     f"{r.get('asr_token_f1_vs_intended')} | {r.get('speaker_cosine_vs_stage1')} | {r.get('gen_seconds')} |")
        else:
            L.append(f"| {r['file']} | {r['target_emotion']} | {str(r.get('status'))[:80]} | | | | | | | | |")
    L.append("")
    L.append(f"Comparison order: {manifest.get('comparison_order')}")
    L.append(f"Errors: {json.dumps(manifest.get('errors', []), ensure_ascii=False)[:800]}")
    (ROOT / "edge_evc_results" / "EDGE_STAGE2_METRICS.md").write_text("\n".join(L), encoding="utf-8")
    log("stage2 done. ok:", sum(1 for r in manifest["results"] if r.get("status") == "ok"),
        "/", len(manifest["results"]), "seconds:", manifest["total_seconds"])


def np_dot(a, b):
    import numpy as np
    a = np.asarray(a, dtype=np.float64).reshape(-1); b = np.asarray(b, dtype=np.float64).reshape(-1)
    d = (np.linalg.norm(a) * np.linalg.norm(b))
    return float(np.dot(a, b) / d) if d else 0.0


def main():
    try:
        main_inner()
    except Exception:
        import traceback
        tb = traceback.format_exc()
        log("CRASH:\n", tb[-3000:])
        (ROOT / "edge_evc_results").mkdir(parents=True, exist_ok=True)
        (ROOT / "edge_evc_results" / "CRASH.txt").write_text(tb, encoding="utf-8")
        mf = ROOT / "edge_evc_results" / "manifest.json"
        m = {}
        if mf.exists():
            try:
                m = json.loads(mf.read_text(encoding="utf-8"))
            except Exception:
                m = {}
        m.setdefault("errors", []).append({"stage": "crash", "traceback_tail": tb[-2000:]})
        mf.write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
