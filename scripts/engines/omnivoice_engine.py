#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
omnivoice_engine.py — موتور جایگزین دوم: OmniVoice (k2-fsa/OmniVoice).

مدل چندزبانه با پشتیبانی ۶۰۰+ زبان از جمله فارسی، معماری Diffusion LM،
کلونینگ صفرشات با رفرنس ۳ تا ۱۰ ثانیه‌ای + متن دقیق رفرنس، کنترل سرعت و
تگ‌های غیرکلامی ([sigh], [surprise-ah], ...). خروجی 24kHz.
نکته: ParsVoice-XTTS گیت‌شده بود (نیاز به توکن HF و قبول شرایط) و بدون توکن
قابل دانلود نیست؛ به همین دلیل OmniVoice عمومی انتخاب شد.
وزن‌ها فقط در کش HF رانر؛ هرگز در ریپو.
"""
import inspect

HF_REPO = "k2-fsa/OmniVoice"


class OmniVoiceEngine:
    def __init__(self):
        self._model = None
        self._prompts = {}

    def load(self):
        if self._model is not None:
            return self._model
        import torch
        from omnivoice import OmniVoice
        self._model = OmniVoice.from_pretrained(
            HF_REPO, device_map="cpu", dtype=torch.float32)
        return self._model

    def _prompt(self, reference_wav, reference_text):
        key = (reference_wav, reference_text)
        if key not in self._prompts:
            try:
                self._prompts[key] = self._model.create_voice_clone_prompt(
                    ref_audio=reference_wav, ref_text=reference_text)
            except Exception as e:
                print(f"create_voice_clone_prompt failed ({e!r}); using raw ref args", flush=True)
                self._prompts[key] = None
        return self._prompts[key]

    def synthesize(self, text, out_wav, reference_wav, reference_text=None,
                   num_step=20, speed=1.0):
        model = self.load()
        import soundfile as sf
        import numpy as np
        kwargs = dict(text=text, num_step=int(num_step), speed=float(speed))
        prompt = self._prompt(reference_wav, reference_text) if reference_text else None
        if prompt is not None:
            kwargs["voice_clone_prompt"] = prompt
        else:
            kwargs["ref_audio"] = reference_wav
            if reference_text:
                kwargs["ref_text"] = reference_text
        # language_id قبول شود اگر امضای نصب‌شده پشتیبانی کند
        try:
            params = inspect.signature(model.generate).parameters
            if "language_id" in params:
                kwargs["language_id"] = "fa"
            elif "language" in params:
                kwargs["language"] = "fa"
            kwargs = {k: v for k, v in kwargs.items() if k in params or k == "text"}
        except Exception:
            pass
        audio = model.generate(**kwargs)
        # خروجی: لیست np.ndarray با نرخ 24000 (طبق README)
        x = audio[0] if isinstance(audio, (list, tuple)) else audio
        x = np.asarray(x, dtype="float32").squeeze()
        if len(x) == 0:
            raise RuntimeError("empty audio returned by OmniVoice")
        peak = float(np.max(np.abs(x)))
        if peak > 0.89:
            x = x * (0.89 / peak)
        sf.write(out_wav, x, 24000, subtype="PCM_16")
        return out_wav
