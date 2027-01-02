"""TTS-facing helpers: SSML emission, cache keys and SSML sanity checks.

The toolkit does not call a TTS HTTP API itself.  It emits a self-contained SSML
document that any SSML-capable engine can consume, plus the metadata needed to
cache and reuse audio.  Arena's ``generate_speech`` tool is the intended runtime
for the actual audio; the emitted SSML is also accepted by Google/Amazon/Azure
and by local engines such as piper.
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path

from .pronunciation import PronunciationResult

# Matches an opening or closing tag, allowing attributes (e.g. <phoneme ...>).
_SSML_TAG_RE = re.compile(r"</?([A-Za-z][A-Za-z0-9:-]*)(?:\s[^<>]*)?/?>" )


@dataclass
class TTSRequest:
    text: str
    voice: str
    lang: str
    ssml: str
    cache_key: str

    def to_dict(self) -> dict:
        return {
            "text": self.text,
            "voice": self.voice,
            "lang": self.lang,
            "ssml": self.ssml,
            "cache_key": self.cache_key,
        }


def make_cache_key(text: str, voice: str, lang: str, ssml: str) -> str:
    payload = json.dumps(
        {"text": text, "voice": voice, "lang": lang, "ssml": ssml},
        ensure_ascii=False,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def build_tts_request(
    result: PronunciationResult,
    *,
    voice: str = "fa-IR-female",
    lang: str = "fa-IR",
) -> TTSRequest:
    return TTSRequest(
        text=result.normalized,
        voice=voice,
        lang=lang,
        ssml=result.ssml,
        cache_key=make_cache_key(result.normalized, voice, lang, result.ssml),
    )


def validate_ssml(ssml: str) -> list[str]:
    """Return a list of structural problems (empty means the SSML is balanced)."""
    problems: list[str] = []
    stack: list[str] = []
    for match in _SSML_TAG_RE.finditer(ssml):
        tag = match.group(1)
        closing = ssml[match.start() + 1] == "/"
        self_closing = ssml[match.end() - 2] == "/"
        if self_closing:
            continue
        if closing:
            if not stack or stack[-1] != tag:
                problems.append(f"mismatched closing </{tag}> at {match.start()}")
            else:
                stack.pop()
        else:
            stack.append(tag)
    if stack:
        problems.append(f"unclosed tags: {stack}")
    if "<speak>" not in ssml or "</speak>" not in ssml:
        problems.append("missing <speak> wrapper")
    return problems


def write_request(path: str | Path, request: TTSRequest) -> Path:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(request.to_dict(), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return target
