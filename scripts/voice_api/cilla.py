#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
cilla.py — آداپتور Oncilla AI / Cilla v2 (موتور اصلی آنلاین فارسی).

مشخصات تأییدشده از مستندات رسمی (https://app.oncillaai.com/docs):
- پایه: https://api.oncillaai.com — هدر x-api-key (از env ‏CILLA_API_KEY)
- مدل‌ها: cilla-lite (بهترین کیفیت) / cilla-mini (سریع‌تر)؛ هر دو هر ۶ صدا
- صداها: parisa, mana, mahtab, neda (زن)؛ milad, shahin (مرد)
- POST /v1/tts → WAV ‏24kHz. فیلدها: model, voice_id, text, temperature,
  emotion, emotion_intensity, stream, timestamps, output_format.
  ⚠️ فیلد ناشناخته = خطای 400؛ فقط فیلدهای مستند فرستاده می‌شوند.
- تگ‌های درون‌متنی: [happy]/[angry]/[sad] با شدت اختیاری [angry:0.9]
  و مکث [pause 0.4s] (بین 0.05 تا 5 ثانیه)
- قیمت: ۱ کردیت/کاراکتر روی Lite، ‏0.7 روی Mini (گرد به بالا).
  پلن رایگان: ۱۰٬۰۰۰ کردیت/ماه، ۱ درخواست هم‌زمان، **فقط غیرتجاری**.
  تجاری نیازمند Starter ‏($9/ماه) — بدون اجازه کاربر فعال نمی‌شود.
- GET /v1/usage (رایگان)، GET /v1/voices، POST /v1/text/preview (رایگان)،
  POST /v1/text/suggest (رایگان)، GET/PUT/DELETE /v1/pronunciations (ذخیره تلفظ)
- خطاها: 400 ورودی بد، 401 کلید، 402 کردیت تمام، 413 بزرگ، 429 هم‌زمانی، 500/503
"""
import json
import os
import urllib.parse

from base import (BaseAdapter, ProviderError, SynthJob, tagged_text)

BASE = "https://api.oncillaai.com"

VOICES = {
    "parisa": {"name_fa": "پریسا", "gender": "female"},
    "mana":   {"name_fa": "مانا", "gender": "female"},
    "mahtab": {"name_fa": "مهتاب", "gender": "female"},
    "neda":   {"name_fa": "ندا", "gender": "female"},
    "milad":  {"name_fa": "میلاد", "gender": "male"},
    "shahin": {"name_fa": "شاهین", "gender": "male"},
}
MODELS = ("cilla-lite", "cilla-mini")


class CillaAdapter(BaseAdapter):
    name = "cilla"
    env_key = "CILLA_API_KEY"

    def __init__(self, model="cilla-lite", **kw):
        super().__init__(**kw)
        assert model in MODELS, model
        self.model = model

    def _headers(self, extra=None):
        h = {"x-api-key": self._api_key(), "content-type": "application/json"}
        if extra:
            h.update(extra)
        return h

    # ---- سنتز اصلی ----
    def _raw_synthesize(self, job: SynthJob):
        if job.voice_id not in VOICES:
            raise ProviderError(self.name, 400,
                                f"صدای نامعتبر: {job.voice_id} (معتبرها: {list(VOICES)})")
        body = {
            "model": job.model or self.model,
            "voice_id": job.voice_id,
            "text": tagged_text(job),
            "temperature": job.temperature,
            "output_format": "wav",
        }
        status, headers, data = self.transport.request(
            "POST", f"{BASE}/v1/tts", self._headers(),
            json.dumps(body, ensure_ascii=False).encode("utf-8"))
        if status != 200:
            msg = ""
            try:
                msg = json.loads(data.decode("utf-8")).get("message", "")
            except Exception:
                msg = data[:200].decode("utf-8", "ignore")
            raise ProviderError(self.name, status, msg)
        h = {str(k).lower(): v for k, v in (headers or {}).items()}
        credits = float(h.get("x-cilla-credits", "0") or 0)
        return data, "wav", credits, h.get("x-request-id", "")

    # ---- متدهای کمکی رایگان/اطلاعاتی ----
    def _json(self, method, path, payload=None):
        status, _, data = self.transport.request(
            method, BASE + path, self._headers(),
            json.dumps(payload, ensure_ascii=False).encode("utf-8")
            if payload is not None else None)
        if status != 200:
            raise ProviderError(self.name, status,
                                data[:300].decode("utf-8", "ignore"))
        return json.loads(data.decode("utf-8"))

    def usage(self):
        """GET /v1/usage — پلن، کردیت مانده، هم‌زمانی. (بدون هزینه)"""
        return self._json("GET", "/v1/usage")

    def list_voices(self):
        return self._json("GET", "/v1/voices")

    def preview_text(self, text, model=None):
        """نمایش متنِ خوانده‌شده پس از نرمال‌سازی (رایگان، بدون صدا)."""
        return self._json("POST", "/v1/text/preview",
                          {"text": text, "model": model or self.model})

    def suggest(self, word):
        """پیشنهاد نوشتن یک کلمه: اعراب / حروف فارسی / آوا. (رایگان)"""
        return self._json("POST", "/v1/text/suggest", {"word": word})

    def put_pronunciation(self, word, value):
        """ذخیره تلفظ یک کلمه/عبارت (لایه تلفظ سمت سرور؛ متن نمایشی دست نخورده)."""
        path = "/v1/pronunciations/" + urllib.parse.quote(word, safe="")
        return self._json("PUT", path, {"value": value})

    def list_pronunciations(self):
        return self._json("GET", "/v1/pronunciations")

    def with_timestamps(self, job: SynthJob, subtitle_format=None):
        """POST /v1/tts/with-timestamps → صدا + تایم‌استمپ کلمه‌ای + زیرنویس اختیاری."""
        body = {"model": job.model or self.model, "voice_id": job.voice_id,
                "text": tagged_text(job), "temperature": job.temperature,
                "output_format": "wav"}
        if subtitle_format:
            body["subtitle_format"] = subtitle_format
        status, _, data = self.transport.request(
            "POST", f"{BASE}/v1/tts/with-timestamps", self._headers(),
            json.dumps(body, ensure_ascii=False).encode("utf-8"))
        if status != 200:
            raise ProviderError(self.name, status,
                                data[:300].decode("utf-8", "ignore"))
        return json.loads(data.decode("utf-8"))


def estimate_credits(chars: int, model: str) -> int:
    """برآورد کردیت قبل از ارسال (۱/کاراکتر Lite، ‏۰٫۷ Mini گرد بالا)."""
    import math
    return chars if model == "cilla-lite" else math.ceil(chars * 0.7)
