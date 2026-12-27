#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
engines.py — آداپتورهای موتورهای گفتار فارسی برای دوبله بازی.

اصل معماری: متن نمایشی (دیالوگ/زیرنویس) همیشه املای نرمال فارسی است.
اصلاح تلفظ فقط در لایه جدا (pronunciation_dict.json) اعمال می‌شود و
هرگز وارد متن نمایشی نمی‌شود.

موتورها:
  PiperEngine       — پایپر محلی (مدل‌های fa_IR): gyro, amir, ganji, mana, haaniye...
  SherpaEngine      — sherpa-onnx (مدل‌های پایپر/مچا از انتشارهای گیت‌هاب k2-fsa)
  EdgeEngine        — صداهای واقعی مایکروسافت fa-IR-DilaraNeural (زن) و
                      fa-IR-FaridNeural (مرد). رایگان ولی سرویس ابری غیررسمی؛
                      نیازمند اینترنت. صدای زن واقعی است، نه تغییر زیربمی.
  MMSEngine         — facebook/mms-tts-fas (مجوز CC-BY-NC: فقط غیرتجاری!)
  OmniVoiceEngine   — کلونینگ صفر-شات از فایل مرجع + طراحی صدا با ویژگی
                      (جنس/سن/زیربمی). وزن‌ها CC-BY-NC. بهترین کیفیت با GPU.
  VoiceCloneStudio  — پوشش پروژه Persian Voice Cloning Studio
                      (github.com/Ahmadreza-Merikh/voice-cloning) که موتور
                      F5-TTS فارسی (Lumos675) و فرانت‌اند فارسی (اضافه،
                      هموگراف، اعداد) را یکجا دارد.

استفاده خط فرمان:
  python engines.py piper  work/voice_engine/models/fa_IR-gyro-medium.onnx "متن" out.wav
  python engines.py edge   fa-IR-DilaraNeural "متن" out.wav
  python engines.py omni-clone  ref.wav "متن مرجع" "متن فارسی" out.wav
  python engines.py omni-design "female, young adult" "متن" out.wav
"""
import asyncio
import json
import os
import sys
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
PRON_DICT = os.path.join(ROOT, "work", "pronunciation_dict.json")

# شش خط مرجع استاندارد پروژه (املای نرمال، بدون اعراب)
REF_LINES = {
    644543: "مرکز! مظنون از جاده منحرف شده و داره بدون کنترل رانندگی می‌کنه. درخواست نیروی کمکی برای تعقیب دارم!",
    644509: "مظنون دور زده و داره خلاف جهت حرکت می‌کنه! درخواست نیروی کمکی فوری دارم!",
    527103: "راننده، بزن کنار و ماشین رو متوقف کن! تکرار می‌کنم، بزن کنار و متوقف شو!",
    788277: "بالگردها به نوارهای میخ‌دار مجهز شدن و دارن تلاش می‌کنن جلوی فرار مظنون‌ها رو بگیرن.",
    644563: "مرکز، درخواست نیروی کمکی فوری دارم!",
    644491: "مظنون از جاده خارج شد! تکرار می‌کنم، از جاده خارج شده و وارد مسیر خارج از جاده شده! درخواست نیروی کمکی فوری دارم!",
}


def apply_pronunciation(text):
    """لایه تلفظ جدا: فقط ورودی موتور گفتار تغییر می‌کند."""
    if not os.path.exists(PRON_DICT):
        return text
    try:
        d = json.load(open(PRON_DICT, encoding="utf-8"))
    except Exception:
        return text
    words = d.get("words", d) if isinstance(d, dict) else {}
    for w in sorted(words, key=len, reverse=True):
        text = text.replace(w, words[w])
    return text


class PiperEngine:
    """مدل پایپر .onnx (+ .onnx.json هم‌نام). روی CPU سریع و آفلاین."""

    def __init__(self, model_onnx):
        self.model_onnx = model_onnx
        self._voice = None

    def _load(self):
        if self._voice is None:
            from piper import PiperVoice  # pip install piper-tts (+ espeak-ng)
            self._voice = PiperVoice.load(self.model_onnx)
        return self._voice

    def synthesize(self, text, out_wav, length_scale=1.0, noise_scale=None):
        v = self._load()
        old_ls, old_ns = v.config.length_scale, v.config.noise_scale
        v.config.length_scale = length_scale
        if noise_scale is not None:
            v.config.noise_scale = noise_scale
        try:
            with wave.open(out_wav, "wb") as wf:
                v.synthesize_wav(apply_pronunciation(text), wf)
        finally:
            v.config.length_scale, v.config.noise_scale = old_ls, old_ns
        return out_wav


class SherpaEngine:
    """sherpa-onnx برای مدل‌های پایپر و مچای fa (دانلود از انتشار گیت‌هاب k2-fsa)."""

    def __init__(self, model_dir):
        self.model_dir = model_dir
        self._tts = None

    def _load(self):
        if self._tts is None:
            import sherpa_onnx  # pip install sherpa-onnx

            files = os.listdir(self.model_dir)
            onnx = [f for f in files if f.endswith(".onnx")]
            acc = next((f for f in onnx if "vocoder" not in f), onnx[0])
            mc = sherpa_onnx.OfflineTtsModelConfig()
            if "vocoder.onnx" in files:  # Matcha
                mc.matcha = sherpa_onnx.OfflineTtsMatchaModelConfig(
                    acoustic_model=os.path.join(self.model_dir, acc),
                    vocoder=os.path.join(self.model_dir, "vocoder.onnx"),
                    tokens=os.path.join(self.model_dir, "tokens.txt"),
                )
            else:  # Piper/VITS
                mc.vits = sherpa_onnx.OfflineTtsVitsModelConfig(
                    model=os.path.join(self.model_dir, acc),
                    tokens=os.path.join(self.model_dir, "tokens.txt"),
                )
            mc.provider = "cpu"
            cfg = sherpa_onnx.OfflineTtsConfig(model=mc, max_num_threads=4)
            self._tts = sherpa_onnx.OfflineTts(cfg)
        return self._tts

    def synthesize(self, text, out_wav):
        import sherpa_onnx

        audio = self._load().generate(apply_pronunciation(text))
        sherpa_onnx.write_wavefile(out_wav, audio.samples, audio.sample_rate)
        return out_wav


class EdgeEngine:
    """
    صداهای واقعی فارسی مایکروسافت (سرویس ابری Edge، رایگان، بدون کلید):
      fa-IR-DilaraNeural = زن واقعی، fa-IR-FaridNeural = مرد واقعی.
    کنترل فقط rate/pitch/volume است؛ احساسات بومی ندارد.
    توجه: نقطه پایانی غیررسمی مایکروسافت است و ممکن است مسدود/تغییر کند.
    هرگز برای «زن کردن» صدای مرد از تغییر زیربمی استفاده نمی‌شود.
    """

    def __init__(self, voice="fa-IR-DilaraNeural"):
        assert voice in ("fa-IR-DilaraNeural", "fa-IR-FaridNeural"), voice
        self.voice = voice

    def synthesize(self, text, out_wav, rate="+0%", pitch="+0Hz"):
        import edge_tts  # pip install edge-tts

        async def _run():
            await edge_tts.Communicate(
                apply_pronunciation(text), self.voice, rate=rate, pitch=pitch
            ).save(out_wav)

        asyncio.run(_run())
        return out_wav


class MMSEngine:
    """facebook/mms-tts-fas — یک گوینده. ⚠️ مجوز CC-BY-NC 4.0 (فقط غیرتجاری)."""

    def __init__(self, model_id="facebook/mms-tts-fas"):
        print("[هشدار مجوز] MMS-TTS تحت CC-BY-NC است: فقط استفاده غیرتجاری.")
        self.model_id = model_id
        self._model = self._tok = None

    def _load(self):
        if self._model is None:
            import torch  # pip install torch (CPU کافی است، کمی کند)
            from transformers import AutoTokenizer, VitsModel

            self._model = VitsModel.from_pretrained(self.model_id)
            self._tok = AutoTokenizer.from_pretrained(self.model_id)
            self._torch = torch
        return self._model

    def synthesize(self, text, out_wav):
        import soundfile as sf
        from scipy.io import wavfile

        model = self._load()
        inputs = self._tok(apply_pronunciation(text), return_tensors="pt")
        with self._torch.no_grad():
            waveform = model(**inputs).waveform
        wavfile.write(out_wav, rate=model.config.sampling_rate,
                      data=waveform.numpy())
        return out_wav


class OmniVoiceEngine:
    """
    OmniVoice (k2-fsa): کلونینگ صفر-شات + طراحی صدا (جنس/سن/زیربمی).
    pip install omnivoice + torch. وزن‌ها CC-BY-NC (غیرتجاری).
    رفرنس ۳ تا ۱۰ ثانیه‌ای تمیز بهترین نتیجه را می‌دهد؛ کلونینگ
    بین‌زبانی (مثلاً رفرنس انگلیسیِ خط اصلی بازی + متن فارسی) لهجه
    رفرنس را منتقل می‌کند — برای حفظ بازیگری باید با گوش کنترل شود.
    """

    def __init__(self, device="auto"):
        import torch
        from omnivoice import OmniVoice

        if device == "auto":
            device = "cuda:0" if torch.cuda.is_available() else "cpu"
        dtype = torch.float16 if device.startswith("cuda") else torch.float32
        self._model = OmniVoice.from_pretrained(
            "k2-fsa/OmniVoice", device_map=device, dtype=dtype)
        self._prompts = {}

    def _prompt(self, ref_audio, ref_text):
        key = os.path.abspath(ref_audio)
        if key not in self._prompts:
            self._prompts[key] = self._model.create_voice_clone_prompt(
                ref_audio=ref_audio, ref_text=ref_text)
        return self._prompts[key]

    def synthesize_clone(self, text, out_wav, ref_audio, ref_text=None, speed=1.0):
        import soundfile as sf

        audio = self._model.generate(
            text=apply_pronunciation(text),
            voice_clone_prompt=self._prompt(ref_audio, ref_text),
            speed=speed)
        sf.write(out_wav, audio[0], 24000)
        return out_wav

    def synthesize_design(self, text, out_wav, instruct, speed=1.0):
        """instruct مثال: "female, young adult" / "male, elderly, low pitch" """
        import soundfile as sf

        audio = self._model.generate(
            text=apply_pronunciation(text), instruct=instruct, speed=speed)
        sf.write(out_wav, audio[0], 24000)
        return out_wav


class VoiceCloneStudioEngine:
    """
    پوشش پروژه دانشجویی Persian Voice Cloning Studio (MIT):
    github.com/Ahmadreza-Merikh/voice-cloning
    شامل F5-TTS فارسی (hf Lumos675/F5_TTS_Persian) + فرانت‌اند فارسی
    (اضافه‌نویسی، رفع هموگراف، تبدیل عدد) و Omnivoice پایه.
    ابتدا مخزن را کلون کنید: git clone .../voice-cloning
    """

    def __init__(self, repo_dir, engine="f5"):
        src = os.path.join(repo_dir, "src")
        if not os.path.isdir(src):
            raise FileNotFoundError(
                f"مخزن voice-cloning در {repo_dir} نیست؛ اول کلونش کنید.")
        sys.path.insert(0, src)
        from voiceclone import Studio
        self._studio = Studio()
        self._engine = engine

    def synthesize(self, text, out_wav, ref_audio, ref_text=None):
        result = self._studio.synthesize(
            text, ref_audio, reference_text=ref_text, engine=self._engine)
        import shutil
        shutil.copyfile(result.output_path, out_wav)
        return out_wav


if __name__ == "__main__":
    a = sys.argv
    if len(a) < 5:
        print(__doc__)
        sys.exit(1)
    mode = a[1]
    if mode == "piper":
        PiperEngine(a[2]).synthesize(a[3], a[4])
    elif mode == "edge":
        EdgeEngine(a[2]).synthesize(a[3], a[4])
    elif mode == "omni-clone":  # omni-clone ref.wav "ref text" "fa text" out.wav
        OmniVoiceEngine().synthesize_clone(a[4], a[5], a[2], a[3])
    elif mode == "omni-design":  # omni-design "female, young adult" "text" out.wav
        OmniVoiceEngine().synthesize_design(a[3], a[4], a[2])
    else:
        print("حالت نامعتبر:", mode)
        sys.exit(1)
    print("OK", a[-1])
