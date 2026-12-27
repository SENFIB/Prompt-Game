#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
pipeline.py — خط لوله دوبله آنلاین با جایگزین خودکار.

ترتیب پیش‌فرض: Cilla Lite → Cilla Mini → Piper آفلاین (پشتیبان).
CAMB/ElevenLabs فقط اگر کاربر صریحاً فعالشان کند (کلید + تأیید پلن).
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
for p in (HERE, os.path.join(ROOT, "scripts", "engines")):
    if p not in sys.path:
        sys.path.insert(0, p)

from base import BaseAdapter, FallbackChain, SynthJob  # noqa: E402
from cilla import CillaAdapter  # noqa: E402


class PiperFallbackAdapter(BaseAdapter):
    """پشتیبان آفلاین موجود پروژه (بدون حذف کارهای قبلی)."""

    name = "piper"
    env_key = ""  # کلید نمی‌خواهد

    def __init__(self, model_onnx=None, **kw):
        super().__init__(**kw)
        self.model_onnx = model_onnx or os.environ.get(
            "PIPER_FA_MODEL",
            os.path.join(ROOT, "work", "voice_engine", "models",
                         "fa_IR-gyro-medium.onnx"))
        self._eng = None

    def is_configured(self):
        return os.path.exists(self.model_onnx)

    def _raw_synthesize(self, job: SynthJob):
        from engines import PiperEngine
        if self._eng is None:
            self._eng = PiperEngine(self.model_onnx)
        import shutil, tempfile
        fd, tmp = tempfile.mkstemp(suffix=".wav")
        os.close(fd)
        try:
            # احساسات آنلاین در پایپر نیست؛ فقط متن خنثی خوانده می‌شود
            self._eng.synthesize(job.text, tmp)
            return open(tmp, "rb").read(), "wav", 0.0, ""
        finally:
            try:
                os.unlink(tmp)
            except OSError:
                pass


def default_chain(include_camb=False, include_elevenlabs=False,
                  piper_model=None) -> FallbackChain:
    adapters = [CillaAdapter("cilla-lite"), CillaAdapter("cilla-mini")]
    if include_camb:
        from camb import CambAdapter
        adapters.append(CambAdapter())
    if include_elevenlabs:
        from elevenlabs import ElevenLabsAdapter
        adapters.append(ElevenLabsAdapter())
    adapters.append(PiperFallbackAdapter(piper_model))
    return FallbackChain(adapters)


def dub_line(chain, text, voice_id, out_wav, emotion=None, intensity=0.8,
             temperature=0.3, segments=None, model=None):
    job = SynthJob(text=text, voice_id=voice_id, emotion=emotion,
                   intensity=intensity, temperature=temperature,
                   segments=segments, model=model)
    return chain.synthesize(job, out_path=out_wav)
