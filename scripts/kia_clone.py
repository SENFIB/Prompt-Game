#!/usr/bin/env python3
"""KiaBush Persian-IPA-to-Speech-F5 zero-shot clone of Voice A (seg1 ref).

G2P: try manual fp32 generation with KiaBush/persian-text-to-ipa-byt5;
fall back to hand-written IPA (following the model card conventions).
Then ASR intelligibility check. Outputs kia_results/*.wav + logs. Exits 0.
"""
import os
import re
import json
import traceback

OUT = "kia_results"
REF = "refs/seg1_first8s.wav"
REF_TEXT_FA = ("مرکز، مظنون از جاده منحرف شد و داره بدون کنترل رانندگی می‌کنه، "
               "درخواست نیروی کمکی برای تعقیب دارم")
LINES = {
    "L1": "مرکز، مظنون از جاده منحرف شد و داره بدون کنترل رانندگی می‌کنه، درخواست نیروی کمکی برای تعقیب دارم",
    "L2": "راننده، بزن کنار و ماشین رو متوقف کن. تکرار می‌کنم. بزن کنار و متوقف شو.",
}
# Hand-written IPA following KiaBush card conventions
# (æ for a, ɒː for â, ʔ hamze, ɣ for q/gh, ɾ for r, tʃ/dʒ/ʃ, colloquial forms)
HAND_IPA = {
    "ref": "mæɾkæz, mæznun æz dʒɒːde monhæɾef ʃod o dɒːɾe bedune kontrol ɾɒːnændeɡi mikone, dæɾxɒːste niɾuje komæki bɾɒːje tæʔɣib dɒːɾæm.",
    "L1": "mæɾkæz, mæznun æz dʒɒːde monhæɾef ʃod o dɒːɾe bedune kontrol ɾɒːnændeɡi mikone, dæɾxɒːste niɾuje komæki bɾɒːje tæʔɣib dɒːɾæm.",
    "L2": "ɾɒːnænde, bezæn kenɒːɾ o mæʃiːn ɾo motævɣef kon. tekɾɒːɾ mikonæm. bezæn kenɒːɾ o motævɣef ʃo.",
}


def log(msg):
    os.makedirs(OUT, exist_ok=True)
    line = str(msg)
    print(line, flush=True)
    with open(os.path.join(OUT, "kia_log.txt"), "a", encoding="utf-8") as f:
        f.write(line + "\n")


def manual_g2p(texts):
    """Load ByT5 G2P in fp32 and generate. Returns dict label->ipa (best effort)."""
    import torch
    from transformers import AutoTokenizer, AutoModelForSeq2SeqLM
    rid = "KiaBush/persian-text-to-ipa-byt5"
    log(f"manual G2P load {rid} (fp32/cpu) ...")
    tok = AutoTokenizer.from_pretrained(rid)
    model = AutoModelForSeq2SeqLM.from_pretrained(rid, torch_dtype=torch.float32).to("cpu").eval()
    log("manual G2P loaded")
    out = {}
    for label, text in texts.items():
        try:
            enc = tok(text, return_tensors="pt", truncation=True, max_length=512)
            with torch.inference_mode():
                gen = model.generate(**enc, max_new_tokens=256, num_beams=2)
            s = tok.decode(gen[0], skip_special_tokens=True).strip()
            out[label] = s
            log(f"manual-g2p[{label}] len={len(s)} :: {s!r}")
        except Exception as ex:
            log(f"manual-g2p[{label}] FAILED {ex!r}")
    return out


def main():
    os.makedirs(OUT, exist_ok=True)
    dump = {}
    try:
        from persian_ipa_to_speech_f5 import PersianIPAToSpeechF5
        # diagnose package G2P convert source (why empty on cpu)
        try:
            import inspect
            from persian_ipa_to_speech_f5 import PersianTextToIPA
            src = inspect.getsource(PersianTextToIPA.convert)
            log(f"convert source head: {src[:1200]}")
        except Exception as ex:
            log(f"convert source unavailable: {ex!r}")

        texts = {"ref": REF_TEXT_FA, "L1": LINES["L1"], "L2": LINES["L2"],
                 "test_salam": "سلام، خوبی؟"}
        g2p_out = {}
        try:
            g2p_out = manual_g2p(texts)
        except Exception as ex:
            log(f"manual G2P FATAL {ex!r}")
            log(traceback.format_exc()[-1200:])

        def pick(label):
            cand = (g2p_out.get(label) or "").strip()
            # sanity: must look like IPA (has latin/IPA chars, length>5)
            if len(cand) > 5 and re.search(r"[a-zæɒʃʒɣɾʔ]", cand):
                return cand, "g2p"
            return HAND_IPA[label], "hand"

        ref_ipa, ref_src = pick("ref")
        dump["ref_ipa"] = ref_ipa
        dump["ref_ipa_source"] = ref_src
        dump["g2p_all"] = g2p_out
        log(f"ref_ipa ({ref_src}): {ref_ipa!r}")

        log("loading PersianIPAToSpeechF5 ...")
        tts = PersianIPAToSpeechF5(device="cpu")
        log("TTS ready")

        for tag in ("L1", "L2"):
            try:
                ipa, src = pick(tag)
                dump[f"{tag}_ipa"] = ipa
                dump[f"{tag}_ipa_source"] = src
                log(f"{tag} ipa ({src}): {ipa!r}")
                out_path = os.path.abspath(os.path.join(OUT, f"kia_{tag}.wav"))
                log(f"{tag} synthesizing -> {out_path}")
                tts.synthesize(ipa, reference_audio=os.path.abspath(REF),
                               reference_ipa=ref_ipa, output=out_path,
                               nfe_step=24, speed=1.0)
                ok = os.path.exists(out_path) and os.path.getsize(out_path) > 1000
                log(f"{tag} {'OK' if ok else 'NO FILE'}")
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
