#!/usr/bin/env python3
"""KiaBush Persian-IPA-to-Speech-F5 zero-shot clone of Voice A (seg1 ref).

Persian text -> IPA (persian-text-to-ipa-byt5) -> F5 DiT cloned from
refs/seg1_first8s.wav -> Vocos 24kHz. Then ASR intelligibility check.
Outputs kia_results/kia_L1.wav, kia_L2.wav + logs. Always exits 0.
"""
import os
import re
import json
import traceback
import inspect

OUT = "kia_results"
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
    with open(os.path.join(OUT, "kia_log.txt"), "a", encoding="utf-8") as f:
        f.write(line + "\n")


def main():
    os.makedirs(OUT, exist_ok=True)
    dump = {}
    try:
        from persian_ipa_to_speech_f5 import PersianIPAToSpeechF5, PersianTextToIPA
        log(f"package API synthesize sig: {inspect.signature(PersianIPAToSpeechF5.synthesize)}")
        try:
            log(f"convert sig: {inspect.signature(PersianTextToIPA.convert)}")
        except Exception:
            pass

        log("loading G2P (PersianTextToIPA) ...")
        g2p = PersianTextToIPA(device="cpu")
        log("G2P ready")

        def to_ipa(text, label):
            outs = {}
            variants = {
                "orig": text,
                "nopunct": re.sub(r"[،,.؟!؛:\-«»\"()]", " ", text),
            }
            for vn, vt in variants.items():
                try:
                    o = g2p.convert(vt.strip())
                    outs[vn] = o
                    log(f"ipa[{label}:{vn}] len={len(o or '')} :: {o!r}")
                except Exception as ex:
                    log(f"ipa[{label}:{vn}] FAILED {ex!r}")
            # tests for debugging empty outputs
            for t in ["سلام، خوبی؟", "مرکز", "سلام"]:
                try:
                    o = g2p.convert(t)
                    log(f"ipa-test {t!r} -> {o!r}")
                except Exception as ex:
                    log(f"ipa-test {t!r} FAILED {ex!r}")
            return outs.get("orig") or outs.get("nopunct") or ""

        ref_ipa = to_ipa(REF_TEXT_FA, "ref")
        dump["ref_ipa"] = ref_ipa
        log(f"ref_ipa final: {ref_ipa!r}")

        log("loading PersianIPAToSpeechF5 ...")
        tts = PersianIPAToSpeechF5(device="cpu")
        log("TTS ready")

        for tag, text in LINES.items():
            try:
                ipa = to_ipa(text, tag)
                dump[f"{tag}_ipa"] = ipa
                log(f"{tag} ipa final: {ipa!r}")
                out_path = os.path.abspath(os.path.join(OUT, f"kia_{tag}.wav"))
                log(f"{tag} synthesizing -> {out_path}")
                try:
                    tts.synthesize(ipa, reference_audio=os.path.abspath(REF),
                                   reference_ipa=ref_ipa, output=out_path)
                except TypeError:
                    tts.synthesize(ipa, os.path.abspath(REF), ref_ipa, out_path)
                ok = os.path.exists(out_path) and os.path.getsize(out_path) > 1000
                log(f"{tag} {'OK' if ok else 'NO FILE'} size={os.path.getsize(out_path) if ok else 0}")
            except Exception as ex:
                log(f"{tag} FAILED {ex!r}")
                log(traceback.format_exc()[-1800:])
        json.dump(dump, open(os.path.join(OUT, "ipa.json"), "w"),
                  ensure_ascii=False, indent=1)
    except Exception as ex:
        log(f"FATAL {ex!r}")
        log(traceback.format_exc()[-2500:])

    # ---- ASR intelligibility ----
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

        def transcribe(m, path):
            a, sr = sf.read(path, dtype="float32")
            if a.ndim > 1:
                a = a.mean(axis=1)
            if sr != 16000:
                g = gcd(sr, 16000)
                a = resample_poly(a, 16000 // g, sr // g).astype("float32")
            segs, _ = m.transcribe(a, language="fa", beam_size=5, vad_filter=True)
            return " ".join(s.text.strip() for s in segs)

        m = WhisperModel("small", device="cpu", compute_type="int8")
        results = {}
        todo = {
            "kia_L1": (os.path.join(OUT, "kia_L1.wav"), LINES["L1"]),
            "kia_L2": (os.path.join(OUT, "kia_L2.wav"), LINES["L2"]),
            "seg1_ref": (REF, LINES["L1"]),
        }
        for key, (path, exp) in todo.items():
            if not os.path.exists(path):
                results[key] = {"error": "missing"}
                continue
            txt = transcribe(m, path)
            f1 = token_f1(txt, exp)
            results[key] = {"f1": f1, "asr_text": txt}
            log(f"ASR {key}: F1={f1} :: {txt}")
        json.dump(results, open(os.path.join(OUT, "asr.json"), "w"),
                  ensure_ascii=False, indent=1)
    except Exception as ex:
        log(f"ASR FATAL {ex!r}")
        log(traceback.format_exc()[-1500:])


if __name__ == "__main__":
    main()
