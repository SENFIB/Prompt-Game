#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
elevenlabs.py — آداپتور ElevenLabs — اختیاری و غیرفعال به‌صورت پیش‌فرض.

یافته‌های بررسی (مستندات/قیمت رسمی، دسامبر ۲۰۲۶):
- فارسی فقط روی مدل eleven_v3 است (۷۴ زبان، کد fas)؛ v2 فارسی ندارد.
- پلن رایگان: ۱۰٬۰۰۰ کردیت/ماه + دسترسی API محدود، ولی **مجوز تجاری
  ندارد** و نیازمند درج نسبت‌دادن (attribution) است؛ صداهای Voice
  Library روی پلن رایگان از API قابل استفاده نیستند.
- مجوز تجاری از پلن Starter شروع می‌شود (پولی) → طبق سیاست پروژه
  بدون تصمیم صریح کاربر فعال نمی‌شود.
- مزیت واقعی: کلونینگ/طراحی صدا و کتابخانه بزرگ صدا (روی پلن پولی).

⚠️ این آداپتور بدون ELEVENLABS_API_KEY و ELEVENLABS_VOICE_ID کار نمی‌کند
و زنده تست نشده است.
"""
import json
import os

from base import BaseAdapter, ProviderNotConfigured, ProviderError, SynthJob, tagged_text

EMO_TAG = {"angry": "[shouting]", "happy": "[excited]", "sad": "[sad]"}


class ElevenLabsAdapter(BaseAdapter):
    name = "elevenlabs"
    env_key = "ELEVENLABS_API_KEY"

    def __init__(self, model_id="eleven_v3", **kw):
        super().__init__(**kw)
        self.model_id = model_id

    def _raw_synthesize(self, job: SynthJob):
        voice_id = job.extra.get("voice_id") or os.environ.get("ELEVENLABS_VOICE_ID")
        if not voice_id:
            raise ProviderNotConfigured(
                self.name, "ELEVENLABS_VOICE_ID تنظیم نشده است.")
        text = tagged_text(job)  # تگ‌های Cilla‌مانند بی‌ضررند؛ v3 تگ صوتی خودش را هم می‌فهمد
        if job.emotion:
            text = f"{EMO_TAG.get(job.emotion, '')} {text}".strip()
        body = {
            "text": text,
            "model_id": job.model or self.model_id,
            "voice_settings": {"stability": 0.35, "similarity_boost": 0.75,
                               "style": 0.5, "use_speaker_boost": True},
        }
        status, headers, data = self.transport.request(
            "POST",
            f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}?output_format=mp3_44100_128",
            {"xi-api-key": self._api_key(), "content-type": "application/json"},
            json.dumps(body, ensure_ascii=False).encode("utf-8"))
        if status != 200:
            raise ProviderError(self.name, status,
                                data[:200].decode("utf-8", "ignore"))
        return data, "mp3", 0.0, headers.get("x-request-id", "")
