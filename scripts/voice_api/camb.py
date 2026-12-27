#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
camb.py — آداپتور CAMB.AI (MARS8) — اختیاری و غیرفعال به‌صورت پیش‌فرض.

یافته‌های بررسی (صفحات رسمی CAMB، دسامبر ۲۰۲۶):
- فارسی پشتیبانی می‌شود؛ مدل‌ها: mars-flash / mars-pro / mars-instruct
  (instruct برای کنترل احساس و اجرا) و mars-8.1.
- تگ احساسی در متن: مثال رسمی «[Excited] We are live!»؛ پارامترهای
  gender/age هم در مثال API آمده‌اند. کلونینگ صدا هم دارد.
- API: پایه https://client.camb.ai/apis با هدر x-api-key؛ استریم TTS
  آنی یا کارهای ناهم‌زمان (ساخت+poll). SDK رسمی: pip install camb-sdk
- پلن رایگان: ۵٬۰۰۰ کردیت **یک‌باره** (نه ماهانه). شرایط تجاری باید
  در حساب بررسی شود. مزیت واقعی نسبت به Cilla: تگ‌های احساسی متنوع‌تر
  و کلونینگ؛ نقطه‌ضعف: کردیت رایگان یک‌باره و کوچک.

⚠️ این آداپتور زنده تست نشده (بدون کلید نمی‌شد). فقط با CAMB_API_KEY
و CAMB_VOICE_ID فعال می‌شود و باید قبل از هر استفاده با نمونه واقعی
راستی‌آزمایی شود.
"""
import os

from base import BaseAdapter, ProviderNotConfigured, SynthJob

EMO_TAG = {"happy": "Excited", "angry": "Angry", "sad": "Sad"}


class CambAdapter(BaseAdapter):
    name = "camb"
    env_key = "CAMB_API_KEY"

    def __init__(self, speech_model="mars-instruct", language="fa", **kw):
        super().__init__(**kw)
        self.speech_model = speech_model
        self.language = language

    def _raw_synthesize(self, job: SynthJob):
        voice_id = job.extra.get("voice_id") or os.environ.get("CAMB_VOICE_ID")
        if not voice_id:
            raise ProviderNotConfigured(
                self.name, "CAMB_VOICE_ID (شناسه عددی صدا) تنظیم نشده است.")
        try:
            from camb.client import CambAI, save_stream_to_file  # pip install camb-sdk
        except ImportError:
            raise ProviderNotConfigured(
                self.name, "SDK نصب نیست: pip install camb-sdk")
        text = job.text
        if job.emotion and job.emotion in EMO_TAG:
            text = f"[{EMO_TAG[job.emotion]}] {text}"
        client = CambAI(api_key=self._api_key())
        stream = client.text_to_speech.tts(
            text=text, language=self.language, voice_id=int(voice_id),
            speech_model=job.model or self.speech_model)
        import tempfile
        fd, tmp = tempfile.mkstemp(suffix=".wav")
        os.close(fd)
        save_stream_to_file(stream, tmp)
        data = open(tmp, "rb").read()
        os.unlink(tmp)
        return data, "wav", 0.0, ""  # کردیت دقیق از هدر این SDK برنمی‌گردد
