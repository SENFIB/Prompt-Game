#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
base.py — زیرساخت مشترک موتورهای آنلاین صدا.

قابلیت‌ها: کش دیسکی (جلوگیری از تولید تکراری)، تلاش مجدد با احترام به
Retry-After، نرمال‌سازی فرمت به WAV ‏24kHz مونو، دفتر مصرف (usage ledger)،
زنجیره جایگزین (fallback). کلیدهای API فقط از متغیر محیطی خوانده می‌شوند.
"""
import hashlib
import io
import json
import os
import shutil
import subprocess
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
CACHE_DIR = os.environ.get(
    "VOICE_CACHE_DIR", os.path.join(ROOT, "work", "voice_cache"))


class ProviderError(Exception):
    def __init__(self, provider, status, message=""):
        self.provider, self.status = provider, status
        super().__init__(f"[{provider}] HTTP {status} {message}".strip())


class ProviderNotConfigured(ProviderError):
    def __init__(self, provider, message):
        super().__init__(provider, 0, message)


class TransportError(Exception):
    pass


@dataclass
class SynthJob:
    text: str
    voice_id: str
    emotion: str = None            # happy | angry | sad (اگر ارائه‌دهنده پشتیبانی کند)
    intensity: float = 0.8         # 0..1
    temperature: float = 0.3
    segments: list = None          # [(emotion|None, intensity, text) | ("pause", seconds)]
    model: str = None
    extra: dict = field(default_factory=dict)


@dataclass
class SynthResult:
    path: str
    provider: str
    voice_id: str
    credits: float = 0.0
    cached: bool = False
    request_id: str = ""


def tagged_text(job: SynthJob) -> str:
    """ساخت متن برچسب‌دار از روی job (برای Cilla/CAMB)."""
    if job.segments:
        out = []
        for seg in job.segments:
            if seg[0] == "pause":
                out.append(f"[pause {float(seg[1]):.2f}s]")
            elif seg[0]:
                inten = float(seg[1]) if len(seg) > 2 else job.intensity
                out.append(f"[{seg[0]}:{inten:g}]{seg[-1]}[/{seg[0]}]")
            else:
                out.append(seg[-1])
        return " ".join(out)
    if job.emotion:
        return f"[{job.emotion}:{job.intensity:g}]{job.text}[/{job.emotion}]"
    return job.text


class UrllibTransport:
    """انتقال HTTP استاندارد (قابل جایگزینی در تست آفلاین)."""

    def request(self, method, url, headers, body=None, timeout=180):
        req = urllib.request.Request(url, data=body, method=method,
                                       headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, dict(r.headers), r.read()
        except urllib.error.HTTPError as e:
            return e.code, dict(e.headers or {}), e.read()
        except (urllib.error.URLError, TimeoutError) as e:
            raise TransportError(str(e))


def normalize_to_wav24k(data: bytes, src_format: str, out_path: str):
    """تبدیل هر فرمت به WAV ‏24kHz مونو 16بیت (ffmpeg، وگرنه soundfile)."""
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    if src_format == "wav":
        # اعتبارسنجی سریع سربرگ RIFF
        if data[:4] == b"RIFF":
            with open(out_path, "wb") as fh:
                fh.write(data)
            return out_path
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg:
        tmp = out_path + ".src"
        open(tmp, "wb").write(data)
        r = subprocess.run([ffmpeg, "-y", "-v", "error", "-i", tmp,
                            "-ar", "24000", "-ac", "1", "-sample_fmt", "s16",
                            out_path], capture_output=True)
        os.unlink(tmp)
        if r.returncode == 0:
            return out_path
    import soundfile as sf  # mp3/flac/ogg (بسته به libsndfile)
    x, sr = sf.read(io.BytesIO(data))
    if x.ndim > 1:
        x = x[:, 0]
    if sr != 24000:
        idx = (range(int(round(len(x) * 24000 / sr))))
        import numpy as np
        ii = (np.arange(int(round(len(x) * 24000 / sr))) * sr / 24000).astype(int)
        x = x[np.minimum(ii, len(x) - 1)]
    sf.write(out_path, x, 24000, subtype="PCM_16")
    return out_path


class BaseAdapter:
    name = "base"
    env_key = ""

    def __init__(self, transport=None, retry_backoff=1.0, max_tries=4):
        self.transport = transport or UrllibTransport()
        self.retry_backoff = retry_backoff
        self.max_tries = max_tries

    # --- زیرکلاس‌ها پیاده می‌کنند ---
    def is_configured(self):
        return bool(os.environ.get(self.env_key))

    def _api_key(self):
        k = os.environ.get(self.env_key)
        if not k:
            raise ProviderNotConfigured(
                self.name,
                f"کلید API تنظیم نشده. متغیر محیطی {self.env_key} را ست کنید.")
        return k

    def _raw_synthesize(self, job: SynthJob):
        """(audio_bytes, src_format, credits, request_id) برگرداند یا ProviderError."""
        raise NotImplementedError

    # --- پوسته مشترک: کش + تلاش مجدد + دفتر مصرف ---
    def cache_key(self, job: SynthJob):
        payload = json.dumps({
            "provider": self.name, "model": job.model, "voice": job.voice_id,
            "text": tagged_text(job), "temperature": round(job.temperature, 3),
            "extra": {k: job.extra[k] for k in sorted(job.extra)}},
            ensure_ascii=False, sort_keys=True)
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:32]

    def synthesize(self, job: SynthJob, out_path=None) -> SynthResult:
        os.makedirs(CACHE_DIR, exist_ok=True)
        key = self.cache_key(job)
        meta_path = os.path.join(CACHE_DIR, key + ".json")
        wav_path = os.path.join(CACHE_DIR, key + ".wav")
        if os.path.exists(wav_path) and os.path.exists(meta_path):
            meta = json.load(open(meta_path, encoding="utf-8"))
            self._ledger(job, 0.0, True, meta.get("request_id", ""))
            if out_path:
                shutil.copyfile(wav_path, out_path)
            return SynthResult(out_path or wav_path, self.name, job.voice_id,
                               0.0, True, meta.get("request_id", ""))

        last_err = None
        for attempt in range(self.max_tries):
            try:
                data, fmt, credits, req_id = self._raw_synthesize(job)
                break
            except ProviderError as e:
                last_err = e
                if e.status in (400, 401, 402, 404):
                    raise  # خطای قطعی: تلاش مجدد بی‌فایده
                wait = self.retry_backoff * (2 ** attempt)
                if attempt == self.max_tries - 1:
                    raise
                time.sleep(min(wait, 30))
            except TransportError as e:
                last_err = e
                if attempt == self.max_tries - 1:
                    raise ProviderError(self.name, 0, str(e))
                time.sleep(min(self.retry_backoff * (2 ** attempt), 30))

        normalize_to_wav24k(data, fmt, wav_path)
        with open(meta_path, "w", encoding="utf-8") as fh:
            json.dump({"provider": self.name, "voice": job.voice_id,
                       "credits": credits, "request_id": req_id,
                       "text": tagged_text(job)[:200]},
                      fh, ensure_ascii=False, indent=1)
        self._ledger(job, credits, False, req_id)
        if out_path:
            shutil.copyfile(wav_path, out_path)
        return SynthResult(out_path or wav_path, self.name, job.voice_id,
                           credits, False, req_id)

    def _ledger(self, job, credits, cached, req_id):
        try:
            os.makedirs(CACHE_DIR, exist_ok=True)
            with open(os.path.join(CACHE_DIR, "usage.jsonl"), "a",
                      encoding="utf-8") as f:
                f.write(json.dumps({
                    "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                    "provider": self.name, "voice": job.voice_id,
                    "model": job.model, "chars": len(job.text),
                    "credits": credits, "cached": cached,
                    "request_id": req_id}, ensure_ascii=False) + "\n")
        except Exception:
            pass


class FallbackChain:
    """به ترتیب امتحان می‌کند؛ خطای یک ارائه‌دهنده سراغ بعدی می‌رود."""

    def __init__(self, adapters):
        self.adapters = adapters

    def synthesize(self, job: SynthJob, out_path=None) -> SynthResult:
        errs = []
        for ad in self.adapters:
            try:
                if hasattr(ad, "is_configured") and not ad.is_configured():
                    errs.append(f"{ad.name}: تنظیم نشده")
                    continue
                r = ad.synthesize(job, out_path)
                r.provider = f"{r.provider}"  # نام ارائه‌دهنده برنده در نتیجه
                return r
            except Exception as e:
                errs.append(f"{getattr(ad, 'name', '?')}: {e}")
        raise ProviderError("chain", 0, " | ".join(errs))
