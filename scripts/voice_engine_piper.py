#!/usr/bin/env python3
# voice_engine_piper.py — موتور گفتار فارسی پایپر (رایگان، محلی، روی ویندوز)
# ورودی: متن تمیز فارسی (بدون اعراب، همان متن دیالوگ/زیرنویس)
# خروجی: فایل WAV. تلفظ اختصاصی فقط از pronunciation_dict.json اعمال می‌شود
# و هرگز وارد متن نمایشی نمی‌شود.
import json, os, sys, wave

HERE = os.path.dirname(os.path.abspath(__file__))
ENGINE_DIR = os.path.join(HERE, "..", "work", "voice_engine")
MODEL = os.path.join(ENGINE_DIR, "models", "fa_IR-gyro-medium.onnx")
DICT_PATH = os.path.join(HERE, "..", "work", "pronunciation_dict.json")

_voice = None

def _load():
    global _voice
    if _voice is None:
        from piper import PiperVoice
        _voice = PiperVoice.load(MODEL)
    return _voice

def apply_pronunciation(text):
    """لایه تلفظ جدا: فقط برای موتور گفتار. متن نمایشی دست نمی‌خورد."""
    if not os.path.exists(DICT_PATH):
        return text
    d = json.load(open(DICT_PATH, encoding="utf-8"))
    words = d.get("words", d) if isinstance(d, dict) else {}
    for w in sorted(words, key=len, reverse=True):
        text = text.replace(w, words[w])
    return text

def synthesize(text, out_wav, length_scale=1.0):
    v = _load()
    spoken = apply_pronunciation(text)
    cfg = v.config
    old = cfg.length_scale
    cfg.length_scale = length_scale
    try:
        with wave.open(out_wav, "wb") as wf:
            v.synthesize_wav(spoken, wf)
    finally:
        cfg.length_scale = old
    return out_wav

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("usage: voice_engine_piper.py TEXT OUT.wav [length_scale]")
        sys.exit(1)
    ls = float(sys.argv[3]) if len(sys.argv) > 3 else 1.0
    synthesize(sys.argv[1], sys.argv[2], ls)
    print("OK", sys.argv[2])
