#!/usr/bin/env python3
"""Zero-shot voice-clone test: reproduce Voice A (seg1 of user reference)
from refs/seg1_first8s.wav using XTTS-v2 and/or F5-TTS on that reference.

Usage: python clone_test.py <engine>   engine in {xtts, f5}
Outputs: clone_results/<engine>_L1.wav, clone_results/<engine>_L2.wav
         clone_results/<engine>_log.txt (appended diagnostics)
Always exits 0 so partial results are committed by the workflow.
"""
import os
import sys
import traceback

REF = "refs/seg1_first8s.wav"
REF_TEXT = ("مرکز، مظنون از جاده منحرف شد و داره بدون کنترل رانندگی می‌کنه، "
            "درخواست نیروی کمکی برای تعقیب دارم")
LINES = {
    "L1": ("مرکز، مظنون از جاده منحرف شد و داره بدون کنترل رانندگی می‌کنه، "
           "درخواست نیروی کمکی برای تعقیب دارم"),
    "L2": "راننده، بزن کنار و ماشین رو متوقف کن. تکرار می‌کنم. بزن کنار و متوقف شو.",
}
OUTDIR = "clone_results"


def log(engine, msg):
    os.makedirs(OUTDIR, exist_ok=True)
    line = f"[{engine}] {msg}"
    print(line, flush=True)
    with open(os.path.join(OUTDIR, f"{engine}_log.txt"), "a", encoding="utf-8") as f:
        f.write(line + "\n")


def run_xtts():
    from TTS.api import TTS  # Coqui TTS
    log("xtts", "loading XTTS-v2 ...")
    try:
        api = TTS(model_name="tts_models/multilingual/multi_dataset/xtts_v2", device="cpu")
    except TypeError:
        api = TTS(model_name="tts_models/multilingual/multi_dataset/xtts_v2")
    log("xtts", "model loaded")
    for tag, text in LINES.items():
        done = False
        for lang in ("fa", "ar"):
            try:
                out = os.path.join(OUTDIR, f"xtts_{tag}.wav")
                api.tts_to_file(text=text, speaker_wav=REF, language=lang, file_path=out)
                if os.path.exists(out) and os.path.getsize(out) > 1000:
                    log("xtts", f"{tag} OK language={lang} size={os.path.getsize(out)}")
                    done = True
                    break
                log("xtts", f"{tag} language={lang} produced no file")
            except Exception as ex:
                log("xtts", f"{tag} language={lang} failed: {ex!r}")
        if not done:
            log("xtts", f"{tag} FAILED both languages")


def run_f5():
    from f5_tts.api import F5TTS
    log("f5", "loading F5-TTS ...")
    tts = F5TTS()
    log("f5", "model loaded")
    for tag, text in LINES.items():
        out = os.path.join(OUTDIR, f"f5_{tag}.wav")
        try:
            res = tts.infer(ref_file=REF, ref_text=REF_TEXT, gen_text=text,
                            file_wave=out, speed=1.0)
            # infer may return (path, wav, sr) or similar; if file missing, try to save array
            if not (os.path.exists(out) and os.path.getsize(out) > 1000):
                wav = None
                sr = 24000
                if isinstance(res, (tuple, list)):
                    for item in res:
                        try:
                            import numpy as np
                            if isinstance(item, np.ndarray):
                                wav = item
                            elif isinstance(item, (int, float)) and 8000 <= item <= 48000:
                                sr = int(item)
                        except Exception:
                            pass
                if wav is not None:
                    import soundfile as sf
                    sf.write(out, wav, sr)
            ok = os.path.exists(out) and os.path.getsize(out) > 1000
            log("f5", f"{tag} {'OK' if ok else 'NO FILE'} res_type={type(res).__name__}")
        except Exception as ex:
            log("f5", f"{tag} failed: {ex!r}")
            log("f5", traceback.format_exc()[-1500:])


def main():
    engine = sys.argv[1] if len(sys.argv) > 1 else "xtts"
    os.makedirs(OUTDIR, exist_ok=True)
    if not os.path.exists(REF):
        log(engine, f"reference missing: {REF}")
        return
    try:
        if engine == "xtts":
            run_xtts()
        elif engine == "f5":
            run_f5()
        else:
            log(engine, "unknown engine")
    except Exception as ex:
        log(engine, f"FATAL {ex!r}")
        log(engine, traceback.format_exc()[-2000:])


if __name__ == "__main__":
    main()
