#!/usr/bin/env python3
"""Round 4: NEW MODEL test (user rejected Chatterbox rounds 1-3 by ear and
demanded a different model from the internet).

Two purpose-built PERSIAN engines, both free/CPU:
  A) Sokhan-goo (jafarahmadi/sokhan-goo-v1-persian-farsi) — F5-TTS v1 fine-tune
     for Persian, phoneme input via ava-negar G2P, zero-shot cloning (3-10s ref
     + transcript), Vocos 24kHz. NOTE: repo may be click-gated on HF; failure
     is recorded, not fatal.
  B) pocket-tts-farsi-v2 ONNX (mehdi-hf weights via nimaone/persian_tts engine)
     — fa text in, voice clone from <=5s prompt; built-in male_news /
     female_narration voices + cloned cast refs.

Cast (same speakers as round 3 hunt where possible):
  MAIN = tahami (male narrator sample), CO = yakideh (male drama),
  FEM  = mana_cinema (female). Ref segments are auto-picked (most dynamic
  5-6s window) and transcribed with faster-whisper for Sokhan-goo.

Outputs: modeltest_results/*.wav + manifest.json + MODELTEST_REPORT.md
"""
import json, math, os, re, subprocess, sys, time
from pathlib import Path

SR = 24000
WORK = Path("modeltest_work").resolve(); OUT = Path("modeltest_results").resolve()
WORK.mkdir(exist_ok=True); OUT.mkdir(exist_ok=True)

# character -> (line tag, emotion, text)
JOBS = [
    ("MAIN", "goal", "گل! گل! چه شوتی زد! استادیوم منفجر شد!"),
    ("MAIN", "anger", "این خطا چیه آخه؟! داور باید کارت قرمز نشون می‌داد!"),
    ("MAIN", "kickoff", "بازی با سوت داور آغاز شد. هر دو تیم هجومی بازی می‌کنند."),
    ("CO", "surprise", "چی؟! این توپ چطور مستقیم رفت توی دروازه؟!"),
    ("CO", "fear", "نه نه نه... توپ داره میره سمت دروازه... خدایا کمک کن!"),
    ("FEM", "sad", "حیف... این فرصت طلایی از دست رفت."),
    ("FEM", "analysis", "تیم میزبان مالکیت توپ را در دست دارد اما هنوز گل نزده."),
]
REF_SOURCES = {  # checkpoint-repo sample voices (clean studio Persian)
    "MAIN": "samples/02_tahami_long_ezafe.wav",
    "CO": "samples/04_yakideh_drama.wav",
    "FEM": "samples/01_mana_cinema.wav",
}
HF_REPO = "ramin-mahmoodi/Chatterbox-Persian-Expressive"


def log(*a):
    print("[modeltest]", *a, flush=True)


def wav_stats_arr(y, sr):
    import numpy as np
    y = np.asarray(y, dtype=np.float32).reshape(-1)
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


def f0_stats_arr(y, sr):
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
    except Exception as e:
        log("f0 failed", type(e).__name__, str(e)[:100])
        return {}


def save_wav(arr, path, peak_target=0.95):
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
    return arr


def load_24k(path):
    import soundfile as sf
    y, sr = sf.read(str(path), dtype="float32", always_2d=False)
    if y.ndim > 1:
        y = y.mean(axis=1)
    if sr != SR:
        import torchaudio
        t = torchaudio.functional.resample(__import__("torch").from_numpy(y).unsqueeze(0), sr, SR)
        y = t.squeeze(0).numpy()
        sr = SR
    return y, sr


def pick_segment(src_path: Path, out_path: Path, seconds: float):
    """Most dynamic window of `seconds` (energy dynamics + loudness)."""
    import numpy as np, soundfile as sf
    y, sr = load_24k(src_path)
    win = int(seconds * sr)
    if len(y) <= win:
        sf.write(str(out_path), y, SR, subtype="PCM_16")
        return out_path, {"start_s": 0.0, "reason": "whole file shorter than window"}
    hop = sr  # 1s hop
    best, best_score, best_at = None, -1e9, 0
    for start in range(0, len(y) - win + 1, hop):
        seg = y[start:start + win]
        frame = int(sr * 0.025)
        nfr = len(seg) // frame
        fr = seg[: nfr * frame].reshape(nfr, frame)
        fr_rms = np.sqrt(np.mean(fr ** 2, axis=1) + 1e-12)
        dyn = float(np.std(np.log(fr_rms + 1e-9)))
        rms_db = 20 * math.log10(float(np.sqrt(np.mean(seg ** 2))) + 1e-12)
        score = dyn + 0.04 * rms_db
        if score > best_score:
            best_score, best_at, best = score, start, seg
    sf.write(str(out_path), best, SR, subtype="PCM_16")
    return out_path, {"start_s": round(best_at / sr, 2), "score": round(best_score, 3),
                      "stats": wav_stats_arr(best, SR)}


def transcribe_fa(path: Path):
    from faster_whisper import WhisperModel
    model = WhisperModel("small", device="cpu", compute_type="int8")
    segs, info = model.transcribe(str(path), language="fa", beam_size=5, vad_filter=True)
    text = "".join(s.text for s in segs).strip()
    return text


def get_cast_refs(manifest):
    from huggingface_hub import hf_hub_download
    refs = {}
    for char, hf_file in REF_SOURCES.items():
        try:
            p = hf_hub_download(repo_id=HF_REPO, filename=hf_file)
            seg6 = WORK / f"ref_{char}_6s.wav"
            seg5 = WORK / f"ref_{char}_5s.wav"
            pick_segment(Path(p), seg6, 6.0)
            pick_segment(Path(p), seg5, 5.0)
            try:
                tr = transcribe_fa(seg6)
            except Exception as e:
                tr = ""
                log("whisper failed for", char, type(e).__name__, str(e)[:150])
            refs[char] = {"hf_file": hf_file, "full_path": p, "seg6": str(seg6), "seg5": str(seg5),
                          "transcript_fa": tr}
            log("REF", char, hf_file, "transcript:", tr[:80])
        except Exception as e:
            import traceback
            err = f"{type(e).__name__}: {str(e)[:200]}"
            manifest.setdefault("errors", []).append({"stage": f"get_cast_refs:{char}", "error": err,
                                                        "traceback_tail": traceback.format_exc()[-1200:]})
            log("REF FAILED", char, err)
    return refs


# ---------------------------------------------------------------- Sokhan-goo
def run_sokhan(refs, manifest):
    import torch
    from huggingface_hub import snapshot_download
    from transformers import AutoTokenizer, AutoModelForSeq2SeqLM
    from f5_tts.model import DiT
    from f5_tts.infer.utils_infer import load_model, load_vocoder, preprocess_ref_audio_text, infer_process

    device = "cpu"
    g2p_id = "jafarahmadi/ava-negar-v1"
    g2p_tok = AutoTokenizer.from_pretrained(g2p_id)
    g2p = AutoModelForSeq2SeqLM.from_pretrained(g2p_id).to(device).eval()

    def to_pho(text):
        text = text.replace("ي", "ی").replace("ك", "ک").replace("‌", " ").replace("ـ", "")
        text = re.sub(r"\s+", " ", text).strip()
        enc = g2p_tok(text, return_tensors="pt", truncation=True, max_length=256).to(device)
        with torch.inference_mode():
            out = g2p.generate(**enc, max_new_tokens=256, num_beams=2)
        return g2p_tok.decode(out[0], skip_special_tokens=True).strip()

    repo_dir = snapshot_download(repo_id="jafarahmadi/sokhan-goo-v1-persian-farsi")
    manifest["sokhan_repo_dir"] = repo_dir
    # locate checkpoint (exact per card, with recursive fallback)
    ckpt = Path(repo_dir) / "Sokhan-goo" / "model.safetensors"
    vocab = Path(repo_dir) / "Sokhan-goo" / "vocab.txt"
    if not ckpt.exists():
        hits = list(Path(repo_dir).rglob("model.safetensors"))
        if hits:
            ckpt = hits[0]
        vh = list(Path(repo_dir).rglob("vocab.txt"))
        if vh:
            vocab = vh[0]
    voc_dir = Path(repo_dir) / "vocoder"
    log("sokhan ckpt:", ckpt, "vocab:", vocab, "vocoder dir exists:", voc_dir.exists())
    vocoder = load_vocoder(vocoder_name="vocos", is_local=True, local_path=str(voc_dir))
    tts_model = load_model(model_cls=DiT,
                           model_cfg=dict(dim=1024, depth=22, heads=16, ff_mult=2, text_dim=512, conv_layers=4),
                           ckpt_path=str(ckpt), vocab_file=str(vocab), device=device)
    tts_model.eval()

    prepared = {}
    for char, r in refs.items():
        if not r["transcript_fa"]:
            log("SKIP sokhan ref", char, "(no transcript)")
            continue
        pho = to_pho(r["transcript_fa"])
        ra, rt = preprocess_ref_audio_text(ref_audio_orig=r["seg6"], ref_text=pho)
        prepared[char] = (ra, rt, pho)

    for char, tag, text in JOBS:
        fname = f"SKG_{char}_{tag}.wav"
        rec = {"file": fname, "engine": "Sokhan-goo(F5-fa)", "character": char, "tag": tag, "text": text}
        if char not in prepared:
            rec["status"] = "SKIPPED (no prepared ref)"
            manifest["results"].append(rec); continue
        try:
            ref_audio, ref_text_p, _ = prepared[char]
            t0 = time.time()
            audio_out, sr, _ = infer_process(
                ref_audio=ref_audio, ref_text=ref_text_p, gen_text=to_pho(text),
                model_obj=tts_model, vocoder=vocoder, device=device,
                nfe_step=24, cfg_strength=1.8, speed=1.0)
            gen_s = round(time.time() - t0, 1)
            arr = save_wav(audio_out, OUT / fname)
            st = wav_stats_arr(arr, SR); st.update(f0_stats_arr(arr, SR))
            rec.update({"status": "ok", "gen_seconds": gen_s, "metrics": st,
                        "phonemes": to_pho(text)})
            log(fname, st)
        except Exception as e:
            rec.update({"status": f"FAILED {type(e).__name__}: {str(e)[:240]}"})
            log(fname, "FAILED", type(e).__name__, str(e)[:200])
        manifest["results"].append(rec)
        (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")


# ---------------------------------------------------------------- pocket ONNX
def to_array(res):
    import numpy as np, soundfile as sf
    if isinstance(res, (tuple, list)):
        res = res[0]
    if isinstance(res, (str, Path)):
        y, sr = sf.read(str(res), dtype="float32", always_2d=False)
        if y.ndim > 1:
            y = y.mean(axis=1)
        return y, sr
    return np.asarray(res, dtype=np.float32).reshape(-1), SR


def run_pocket(refs, manifest):
    repo = WORK / "persian_tts"
    orig_cwd = os.getcwd()
    if not repo.exists():
        subprocess.run(["git", "clone", "--depth", "1", "https://github.com/nimaone/persian_tts", str(repo)],
                       check=True, capture_output=True, text=True, timeout=600)
    os.chdir(repo)
    from huggingface_hub import snapshot_download
    snapshot_download(repo_id="Nimaone/pocket-tts-farsi-v2-onnx", local_dir=str(repo / "model" / "onnx"))
    log("pocket onnx pkg ready")
    sys.path.insert(0, str(repo / "scripts"))
    eng = None
    try:
        from tts_onnx import OnnxTts
        try:
            eng = OnnxTts(seed=42)
        except TypeError:
            eng = OnnxTts()
        log("pocket engine loaded via python API")
    except Exception as e:
        log("pocket python API unavailable, will use CLI fallback:", type(e).__name__, str(e)[:200])

    builtin = {"MAIN": str(repo / "voices" / "male_news.wav"),
               "CO": str(repo / "voices" / "male_news.wav"),
               "FEM": str(repo / "voices" / "female_narration.wav")}
    cloned = {c: r["seg5"] for c, r in refs.items()}
    for src_name, voices in [("PKB", builtin), ("PKC", cloned)]:
        for char, tag, text in JOBS:
            fname = f"{src_name}_{char}_{tag}.wav"
            rec = {"file": fname, "engine": f"pocket-tts-farsi-v2-onnx/{'builtin' if src_name=='PKB' else 'cloned'}",
                   "character": char, "tag": tag, "text": text, "voice": voices.get(char)}
            try:
                t0 = time.time()
                if eng is not None:
                    res = eng.synthesize_text(text, voices[char], mode="pack")
                    arr, sr = to_array(res)
                else:
                    outp = str((OUT / fname).resolve())
                    subprocess.run([sys.executable, str(repo / "scripts" / "tts_onnx.py"),
                                    text, str(Path(voices[char]).resolve()), outp,
                                    "--seed", "42", "--pack"],
                                   check=True, capture_output=True, text=True, timeout=600, cwd=str(repo))
                    arr, sr = to_array(outp)
                if sr != SR:
                    import torchaudio, torch
                    t = torchaudio.functional.resample(torch.from_numpy(np.asarray(arr)).unsqueeze(0), sr, SR)
                    arr = t.squeeze(0).numpy()
                gen_s = round(time.time() - t0, 1)
                arr = save_wav(arr, OUT / fname)
                st = wav_stats_arr(arr, SR); st.update(f0_stats_arr(arr, SR))
                rec.update({"status": "ok", "gen_seconds": gen_s, "metrics": st})
                log(fname, st)
            except Exception as e:
                rec.update({"status": f"FAILED {type(e).__name__}: {str(e)[:240]}"})
                log(fname, "FAILED", type(e).__name__, str(e)[:200])
            manifest["results"].append(rec)
            (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    os.chdir(Path.cwd().anchor + str(Path.cwd()))  # no-op safeguard; paths are absolute now


def main_inner():
    t_start = time.time()
    manifest = {"round": 4, "purpose": "NEW Persian model test (Sokhan-goo F5-fa + pocket-tts-farsi-v2 ONNX) after Chatterbox rejection",
                "jobs": JOBS, "results": []}
    refs = get_cast_refs(manifest)
    manifest["cast_refs"] = {k: {"hf_file": v["hf_file"], "transcript_fa": v["transcript_fa"]} for k, v in refs.items()}

    try:
        run_sokhan(refs, manifest)
        manifest.setdefault("engines", {})["Sokhan-goo"] = "OK" if any(r["engine"].startswith("Sokhan") and r.get("status") == "ok" for r in manifest["results"]) else "ran but no ok files"
    except Exception as e:
        manifest["engines"] = {**manifest.get("engines", {}),
                               "Sokhan-goo": f"FAILED {type(e).__name__}: {str(e)[:300]}"}
        log("Sokhan-goo engine FAILED:", type(e).__name__, str(e)[:250])

    try:
        run_pocket(refs, manifest)
        manifest["engines"] = {**manifest.get("engines", {}),
                               "pocket-tts-farsi-v2-onnx": "OK" if any(r["engine"].startswith("pocket") and r.get("status") == "ok" for r in manifest["results"]) else "ran but no ok files"}
    except Exception as e:
        manifest["engines"] = {**manifest.get("engines", {}),
                               "pocket-tts-farsi-v2-onnx": f"FAILED {type(e).__name__}: {str(e)[:300]}"}
        log("pocket engine FAILED:", type(e).__name__, str(e)[:250])

    manifest["total_seconds"] = round(time.time() - t_start, 1)
    (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")

    L = ["# Round 4 — new Persian models (real audio)",
         "",
         "Chatterbox rounds 1-3 rejected by ear. This round: Sokhan-goo (F5-TTS Persian fine-tune, phoneme input, zero-shot cloning) "
         "and pocket-tts-farsi-v2 ONNX (973h Persian training, <=5s voice prompts). Same cast lines as before.",
         f"Engines: {json.dumps(manifest.get('engines', {}), ensure_ascii=False)}",
         ""]
    L.append("## Cast refs")
    for c, r in manifest["cast_refs"].items():
        L.append(f"- {c}: {r['hf_file']} — whisper transcript: {r['transcript_fa'][:90]}")
    L.append("")
    L.append("| file | engine | char | tag | dur(s) | RMS dB | logRMS-std | F0 | IQR% | gen(s) |")
    L.append("|---|---|---|---|---|---|---|---|---|---|")
    for r in manifest["results"]:
        if r.get("status") == "ok":
            m = r["metrics"]
            L.append(f"| {r['file']} | {r['engine']} | {r['character']} | {r['tag']} | {m.get('duration_s')} | "
                     f"{m.get('rms_db')} | {m.get('logrms_std')} | {m.get('f0_median_hz')} | {m.get('f0_iqr_pct')} | {r.get('gen_seconds')} |")
        else:
            L.append(f"| {r['file']} | {r['engine']} | {r['character']} | {r['tag']} | {str(r.get('status'))[:90]} | | | | | |")
    L.append("")
    L.append("## Licenses / notes")
    L.append("- Sokhan-goo card states MIT (base F5-TTS weights upstream are CC-BY-NC; verify before any commercial use).")
    L.append("- pocket-tts-farsi-v2 weights: CC-BY-NC-4.0 (non-commercial).")
    L.append("- Metrics are loudness/pitch proxies only — the user's ears decide (previous rounds proved this).")
    L.append(f"- Total runtime: {manifest['total_seconds']}s")
    (OUT / "MODELTEST_REPORT.md").write_text("\n".join(L), encoding="utf-8")
    ok = [r for r in manifest["results"] if r.get("status") == "ok"]
    log("done. ok:", len(ok), "/", len(manifest["results"]), "seconds:", manifest["total_seconds"])


def main():
    try:
        main_inner()
    except Exception:
        import traceback
        tb = traceback.format_exc()
        log("CRASH:\n", tb[-3000:])
        (OUT / "CRASH.txt").write_text(tb, encoding="utf-8")
        mf = OUT / "manifest.json"
        if mf.exists():
            try:
                m = json.loads(mf.read_text(encoding="utf-8"))
            except Exception:
                m = {}
        else:
            m = {"round": 4, "results": []}
        m.setdefault("errors", []).append({"stage": "main_crash", "traceback_tail": tb[-2000:]})
        mf.write_text(json.dumps(m, ensure_ascii=False, indent=1), encoding="utf-8")
        rep = ["# Round 4 — CRASH recorded (see manifest errors + CRASH.txt)", "", "```", tb[-2500:], "```"]
        (OUT / "MODELTEST_REPORT.md").write_text("\n".join(rep), encoding="utf-8")


if __name__ == "__main__":
    main()
