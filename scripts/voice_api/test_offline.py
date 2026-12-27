#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
test_offline.py — تست آفلاین آداپتورها با انتقال جعلی (بدون شبکه و کلید واقعی).

اجرا:  python scripts\\voice_api\\test_offline.py
"""
import io
import json
import os
import sys
import tempfile
import unittest
import wave as wavmod

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import base  # noqa: E402
from base import FallbackChain, ProviderError, SynthJob  # noqa: E402
from cilla import VOICES, CillaAdapter  # noqa: E402


def tiny_wav():
    buf = io.BytesIO()
    with wavmod.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(24000)
        w.writeframes(b"\x00\x10" * 2400)
    return buf.getvalue()


class FakeTransport:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def request(self, method, url, headers, body=None, timeout=180):
        self.calls.append({"method": method, "url": url,
                           "headers": dict(headers), "body": body})
        if not self.responses:
            raise AssertionError("پاسخ جعلی تمام شد")
        return self.responses.pop(0)


class StubAdapter(base.BaseAdapter):
    name = "stub"

    def is_configured(self):
        return True

    def _raw_synthesize(self, job):
        return tiny_wav(), "wav", 0.0, "stub-1"


class TestCillaOffline(unittest.TestCase):
    def setUp(self):
        os.environ["CILLA_API_KEY"] = "cilla_testkey"
        base.CACHE_DIR = tempfile.mkdtemp(prefix="voicecache_")

    def test_catalog_six_voices(self):
        self.assertEqual(len(VOICES), 6)
        g = [v["gender"] for v in VOICES.values()]
        self.assertEqual(g.count("female"), 4)
        self.assertEqual(g.count("male"), 2)

    def test_request_shape(self):
        ft = FakeTransport([(200, {"X-Cilla-Credits": "42",
                                   "X-Request-ID": "r1"}, tiny_wav())])
        ad = CillaAdapter("cilla-lite", transport=ft, retry_backoff=0)
        job = SynthJob(text="راننده، بزن کنار!", voice_id="parisa",
                       emotion="angry", intensity=1.0, temperature=0.3,
                       model="cilla-lite")
        r = ad.synthesize(job)
        self.assertEqual(len(ft.calls), 1)
        call = ft.calls[0]
        self.assertEqual(call["headers"]["x-api-key"], "cilla_testkey")
        body = json.loads(call["body"].decode("utf-8"))
        self.assertEqual(set(body), {"model", "voice_id", "text",
                                     "temperature", "output_format"})
        self.assertEqual(body["voice_id"], "parisa")
        self.assertIn("[angry:1]", body["text"])
        self.assertIn("[/angry]", body["text"])
        self.assertEqual(body["output_format"], "wav")
        self.assertEqual(r.credits, 42.0)

    def test_cache_hit_no_second_call(self):
        ft = FakeTransport([(200, {"X-Cilla-Credits": "10"}, tiny_wav())])
        ad = CillaAdapter("cilla-mini", transport=ft, retry_backoff=0)
        job = SynthJob(text="سلام", voice_id="milad", model="cilla-mini")
        ad.synthesize(job)
        r2 = ad.synthesize(job)
        self.assertEqual(len(ft.calls), 1)
        self.assertTrue(r2.cached)
        self.assertEqual(r2.credits, 0.0)

    def test_retry_429_then_success(self):
        ft = FakeTransport([(429, {"Retry-After": "0"}, b"busy"),
                            (200, {"X-Cilla-Credits": "5"}, tiny_wav())])
        ad = CillaAdapter("cilla-lite", transport=ft, retry_backoff=0)
        r = ad.synthesize(SynthJob(text="تست", voice_id="neda",
                                   model="cilla-lite"))
        self.assertEqual(len(ft.calls), 2)
        self.assertFalse(r.cached)

    def test_402_no_retry(self):
        ft = FakeTransport([(402, {}, b'{"message":"no credits"}')])
        ad = CillaAdapter("cilla-lite", transport=ft, retry_backoff=0)
        with self.assertRaises(ProviderError) as cm:
            ad.synthesize(SynthJob(text="تست", voice_id="milad",
                                   model="cilla-lite"))
        self.assertEqual(cm.exception.status, 402)
        self.assertEqual(len(ft.calls), 1)

    def test_segments_pause_tag(self):
        ft = FakeTransport([(200, {"X-Cilla-Credits": "9"}, tiny_wav())])
        ad = CillaAdapter("cilla-lite", transport=ft, retry_backoff=0)
        job = SynthJob(text="", voice_id="milad", model="cilla-lite",
                       segments=[("sad", 0.85, "همه‌چیز تموم شد."),
                                 ("pause", 0.9),
                                 (None, 0, "برمی‌گردیم.")])
        ad.synthesize(job)
        body = json.loads(ft.calls[0]["body"].decode("utf-8"))
        self.assertIn("[pause 0.90s]", body["text"])
        self.assertIn("[sad:0.85]", body["text"])

    def test_fallback_chain(self):
        ft = FakeTransport([(401, {}, b"bad key")])
        bad = CillaAdapter("cilla-lite", transport=ft, retry_backoff=0)
        chain = FallbackChain([bad, StubAdapter()])
        r = chain.synthesize(SynthJob(text="سلام", voice_id="milad",
                                      model="cilla-lite"))
        self.assertEqual(r.provider, "stub")

    def test_ledger_written(self):
        ft = FakeTransport([(200, {"X-Cilla-Credits": "7"}, tiny_wav())])
        ad = CillaAdapter("cilla-lite", transport=ft, retry_backoff=0)
        ad.synthesize(SynthJob(text="دفتر", voice_id="mana",
                               model="cilla-lite"))
        ledger = os.path.join(base.CACHE_DIR, "usage.jsonl")
        self.assertTrue(os.path.exists(ledger))
        rows = [json.loads(x) for x in open(ledger, encoding="utf-8")]
        self.assertEqual(rows[-1]["credits"], 7.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
