#!/usr/bin/env python3
"""Sokhan-goo (Persian F5-TTS) zero-shot clone of Voice A from seg1 reference.

Pipeline: Persian text -> ava-negar T5 G2P -> phonemes -> Sokhan-goo DiT
(cloned from refs/seg1_first8s.wav) -> Vocos 24kHz.
Outputs sokhan_results/sok_L1.wav, sok_L2.wav + phonemes/asr diagnostics.
Always exits 0 so partial results are committed by the workflow.
"""
import os
import re
import json
import traceback

OUT = "sokhan_results"
REF = "refs/seg1_first8s.wav"
REF_TEXT_FA = ("مرکز، مظنون از جاده منحرف شد و داره بدون کنترل رانندگی می‌کنه، "
               "درخواست نیروی کمکی برای تعقیب دارم")
LINES = {
    "L1": "مرکز، مظنون از جاده منحرف شد و داره بدون کنترل رانندگی می‌کنه، درخواست نیروی کمکی برای تعقیب دارم",
    "L2": "راننده، بزن کنار و ماشین رو متوقف کن. تکرار می‌کنم. بزن کنار و متوقف شو.",
}


def log(msg):
    os.makedirs(OUT, exist_ok=True)
    line = str(msg)
    print(line, flush=True)
    with open(os.path.join(OUT, "sokhan_log.txt"), "a", encoding="utf-8") as f:
        f.write(line + "\n")


def chunk_text(text):
    # split at Persian punctuation boundaries into <= ~25-word chunks
    parts = re.split(r"(?<=[،,.؟!؛:])\s+", text.strip())
    parts = [p.strip() for p in parts if p.strip()]
    chunks, cur = [], ""
    for p in parts:
        cand = (cur + " " + p).strip()
        if len(cand.split()) <= 25 or not cur:
            cur = cand
        else:
            chunks.append(cur)
            cur = p
    if cur:
        chunks.append(cur)
    return chunks


def main():
    os.makedirs(OUT, exist_ok=True)
    try:
        import torch
        import numpy as np
        import soundfile as sf
        from huggingface_hub import snapshot_download
        from transformers import AutoTokenizer, AutoModelForSeq2SeqLM
        from f5_tts.model import DiT
        from f5_tts.infer.utils_infer import load_model, load_vocoder, preprocess_ref_audio_text, infer_process

        device = "cuda" if torch.cuda.is_available() else "cpu"
        log(f"device={device} torch={torch.__version__}")

        # ---- G2P ----
        g2p_id = "jafarahmadi/ava-negar-v1"
        log("loading G2P ...")
        g2p_tok = AutoTokenizer.from_pretrained(g2p_id)
        g2p_model = AutoModelForSeq2SeqLM.from_pretrained(g2p_id).to(device).eval()
        log("G2P loaded")

        def text_to_phonemes(text):
            text = text.replace("ي", "ی").replace("ك", "ک").replace("ـ", "")
            text = re.sub(r"\s+", " ", text).strip()
            enc = g2p_tok(text, return_tensors="pt", truncation=True, max_length=256).to(device)
            with torch.inference_mode():
                out = g2p_model.generate(**enc, max_new_tokens=256, num_beams=2)
            return g2p_tok.decode(out[0], skip_special_tokens=True).strip()

        # ---- model ----
        log("downloading Sokhan-goo snapshot ...")
        repo_dir = snapshot_download(repo_id="jafarahmadi/sokhan-goo-v1-persian-farsi")
        log(f"snapshot at {repo_dir}")
        for root, dirs, files in os.walk(repo_dir):
            rel = os.path.relpath(root, repo_dir)
            log(f" dir {rel}: {files[:12]}")
        vocoder = load_vocoder(vocoder_name="vocos", is_local=True, local_path=f"{repo_dir}/vocoder")
        f5_cfg = dict(dim=1024, depth=22, heads=16, ff_mult=2, text_dim=512, conv_layers=4)
        tts_model = load_model(
            model_cls=DiT, model_cfg=f5_cfg,
            ckpt_path=f"{repo_dir}/Sokhan-goo/model.safetensors",
            vocab_file=f"{repo_dir}/Sokhan-goo/vocab.txt",
            device=device,
        )
        tts_model.eval()
        log("Sokhan-goo loaded")

        # ---- reference (Voice A = seg1) ----
        ref_pho = text_to_phonemes(REF_TEXT_FA)
        log(f"ref phonemes: {ref_pho}")
        ref_audio, ref_text_processed = preprocess_ref_audio_text(
            ref_audio_orig=REF, ref_text=ref_pho)
        log(f"ref_text_processed: {ref_text_processed!r}")

        phonemes_dump = {"ref": ref_pho}
        for tag, text in LINES.items():
            chunks = chunk_text(text)
            log(f"{tag}: {len(chunks)} chunk(s): {chunks}")
            pieces = []
            sr = 24000
            for ci, ch in enumerate(chunks):
                pho = text_to_phonemes(ch)
                phonemes_dump[f"{tag}_c{ci}"] = pho
                log(f"{tag} chunk{ci} phonemes: {pho}")
                with torch.inference_mode():
                    audio_out, sr, _ = infer_process(
                        ref_audio=ref_audio,
                        ref_text=ref_text_processed,
                        gen_text=pho,
                        model_obj=tts_model,
                        vocoder=vocoder,
                        device=device,
                        nfe_step=24,
                        cfg_strength=1.8,
                        speed=1.0,
                    )
                audio_out = np.asarray(audio_out, dtype=np.float64).reshape(-1)
                log(f"{tag} chunk{ci} audio dur={len(audio_out)/sr:.2f}s peak={np.max(np.abs(audio_out)):.3f}")
                pieces.append(audio_out)
                pieces.append(np.zeros(int(sr * 0.12)))
            full = np.concatenate(pieces) if pieces else np.zeros(0)
            peak = np.max(np.abs(full)) if len(full) else 0
            if peak > 0.99:
                full = full * (0.95 / peak)
            out_path = os.path.join(OUT, f"sok_{tag}.wav")
            sf.write(out_path, full, sr, subtype="PCM_16")
            log(f"{tag} written {out_path} dur={len(full)/sr:.2f}s sr={sr}")
        json.dump(phonemes_dump, open(os.path.join(OUT, "phonemes.json"), "w"),
                  ensure_ascii=False, indent=1)
    except Exception as ex:
        log(f"FATAL {ex!r}")
        log(traceback.format_exc()[-2500:])

    # ---- ASR intelligibility (also for reference baseline) ----
    try:
        import numpy as np
        import soundfile as sf
        from scipy.signal import resample_poly
        from math import gcd
        from collections import Counter
        from faster_whisper import WhisperModel

        def norm(s):
            s = s.replace("ي", "ی").replace("ك", "ک").replace("‌", " ").replace("‍", "")
            s = re.sub(r"[^\w\s]", " ", s, flags=re.UNICODE)
            return s.split()

        def token_f1(hyp, ref):
            h, r = norm(hyp), norm(ref)
            if not h or not r:
                return 0.0
            inter = sum((Counter(h) & Counter(r)).values())
            p, rc = inter / len(h), inter / len(r)
            return round(2 * p * rc / max(p + rc, 1e-9), 3)

        def transcribe(path):
            a, sr = sf.read(path, dtype="float32")
            if a.ndim > 1:
                a = a.mean(axis=1)
            if sr != 16000:
                g = gcd(sr, 16000)
                a = resample_poly(a, 16000 // g, sr // g).astype("float32")
            segs, _info = m.transcribe(a, language="fa", beam_size=5, vad_filter=True)
            return " ".join(s.text.strip() for s in segs)

        m = WhisperModel("small", device="cpu", compute_type="int8")
        results = {}
        todo = {
            "sok_L1": os.path.join(OUT, "sok_L1.wav"),
            "sok_L2": os.path.join(OUT, "sok_L2.wav"),
            "seg1_ref": REF,
        }
        expected = {
            "sok_L1": LINES["L1"], "seg1_ref": LINES["L1"], "sok_L2": LINES["L2"],
        }
        for key, path in todo.items():
            if not os.path.exists(path):
                results[key] = {"error": "missing"}
                continue
            txt = transcribe(path)
            f1 = token_f1(txt, expected[key])
            results[key] = {"f1": f1, "asr_text": txt}
            log(f"ASR {key}: F1={f1} :: {txt}")
        json.dump(results, open(os.path.join(OUT, "asr.json"), "w"),
                  ensure_ascii=False, indent=1)
    except Exception as ex:
        log(f"ASR FATAL {ex!r}")
        log(traceback.format_exc()[-1500:])


if __name__ == "__main__":
    main()
