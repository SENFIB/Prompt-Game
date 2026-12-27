#!/usr/bin/env python3
"""EVC pipeline STAGE 1: neutral Persian voices with the proven Chatterbox
Persian Expressive engine (same loader as rounds 1-3). These neutral WAVs are
the exact sources that Stage 2 (Vevo-Style EVC) will transform, preserving
speaker identity (timbre reference = the source wav itself).

Outputs: evc_results/stage1/{MAIN_neutral,FEM_neutral}.wav + manifest_part.json
"""
import json, math, time
from pathlib import Path

SR = 24000
ROOT = Path.cwd().resolve()
OUT = ROOT / "evc_results" / "stage1"
OUT.mkdir(parents=True, exist_ok=True)
HF_REPO = "ramin-mahmoodi/Chatterbox-Persian-Expressive"

# character -> (repo sample ref, neutral text)
CAST = {
    "MAIN": ("samples/02_tahami_long_ezafe.wav",
             "توپ به سمت دروازه میرود و بازیکن با پای راست شوت میزند"),
    "FEM": ("samples/01_mana_cinema.wav",
            "تیم میزبان در نیمه دوم بازی را بهتر شروع کرده است"),
}
NEUTRAL = dict(exaggeration=0.35, cfg_weight=0.5, temperature=0.6, seed=42)


def log(*a):
    print("[evc-s1]", *a, flush=True)


def wav_stats(path):
    import numpy as np, soundfile as sf
    y, sr = sf.read(str(path), dtype="float32", always_2d=False)
    if y.ndim > 1:
        y = y.mean(axis=1)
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
    return {"duration_s": round(dur, 3), "sample_rate": sr,
            "rms_db": round(20 * math.log10(rms + 1e-12), 1),
            "peak": round(float(np.max(np.abs(y))) if len(y) else 0.0, 4),
            "logrms_std": round(dyn, 4)}


def load_model():
    import torch
    from chatterbox.mtl_tts import ChatterboxMultilingualTTS
    from huggingface_hub import hf_hub_download
    from safetensors.torch import load_file
    t0 = time.time()
    model = ChatterboxMultilingualTTS.from_pretrained(device="cpu")
    ckpt = hf_hub_download(repo_id=HF_REPO, filename="t3_fa_expressive.safetensors")
    sd = load_file(ckpt, device="cpu")
    sd = {k: v for k, v in sd.items() if not k.startswith("patched_model.")}
    model.t3.load_state_dict(sd, strict=True)
    model.t3.eval()
    log(f"chatterbox loaded in {time.time()-t0:.1f}s")
    return model


def main():
    import torch, numpy as np, soundfile as sf
    from huggingface_hub import hf_hub_download
    manifest = {"stage": 1, "engine": "Chatterbox Persian Expressive (ramin-mahmoodi t3_fa_expressive.safetensors)",
                "params": NEUTRAL, "results": []}
    model = load_model()
    for char, (ref_file, text) in CAST.items():
        ref = hf_hub_download(repo_id=HF_REPO, filename=ref_file)
        rec = {"character": char, "ref_hf_file": ref_file, "text": text, **NEUTRAL}
        try:
            torch.manual_seed(NEUTRAL["seed"])
            t0 = time.time()
            wav = model.generate(text, language_id=None, audio_prompt_path=str(ref),
                                 exaggeration=NEUTRAL["exaggeration"], cfg_weight=NEUTRAL["cfg_weight"],
                                 temperature=NEUTRAL["temperature"], repetition_penalty=1.6)
            arr = wav.detach().cpu().float().squeeze().numpy() if hasattr(wav, "detach") else np.asarray(wav).squeeze()
            arr = np.clip(np.asarray(arr, dtype=np.float32).reshape(-1), -1.0, 1.0)
            peak = float(np.max(np.abs(arr))) if len(arr) else 0.0
            if peak > 1e-6:
                arr = arr * (0.95 / peak)
            out = OUT / f"{char}_neutral.wav"
            sf.write(str(out), arr, SR, subtype="PCM_16")
            rec.update({"status": "ok", "file": out.name, "gen_seconds": round(time.time() - t0, 1),
                        "metrics": wav_stats(out)})
            log(out.name, rec["metrics"])
        except Exception as e:
            import traceback
            rec.update({"status": f"FAILED {type(e).__name__}: {str(e)[:240]}",
                        "traceback_tail": traceback.format_exc()[-1200:]})
            log("FAILED", char, type(e).__name__, str(e)[:200])
        manifest["results"].append(rec)
        (OUT / "manifest_part.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    log("stage1 done:", [(r["character"], r.get("status")) for r in manifest["results"]])


if __name__ == "__main__":
    main()
