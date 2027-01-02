"""The pronunciation preprocessing pipeline.

Order of operations (all reversible, original text always preserved):

1. protect placeholders / markup / escape codes
2. Persian Unicode normalisation
3. per-segment language detection
4. Finglish -> Persian script when a Latin run is actually Persian
5. dictionary lookup, then rule-based G2P for unknown words
6. SSML/phoneme emission with per-segment language tags
7. restore protected spans
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from .bidi import bidi_isolate
from .dictionary import PronunciationDictionary
from .g2p import G2PResult, finglish_to_persian, persian_g2p
from .langid import Segment, segment_text
from .normalize import (
    PERSIAN_RE,
    PERSIAN_WORD_RE,
    normalize_persian,
    normalize_persian_digits,
    protected_spans,
)

def _sentinel(index: int) -> str:
    """Private-use sentinel that survives normalisation and segmentation.

    It must contain neither digits (they would be Persian-ised) nor Latin
    letters (they would be classified as an English segment).
    """
    return "\ue000" + chr(0xE001 + index) + "\ue000"


@dataclass
class PronunciationResult:
    original: str
    normalized: str
    reading: list[dict[str, str]]
    ipa: str
    phonemes: list[str]
    ssml: str
    confidence: float
    warnings: list[str] = field(default_factory=list)
    cache_hit: bool = False

    def to_dict(self) -> dict:
        return {
            "original": self.original,
            "normalized": self.normalized,
            "reading": self.reading,
            "ipa": self.ipa,
            "phonemes": self.phonemes,
            "ssml": self.ssml,
            "confidence": self.confidence,
            "warnings": self.warnings,
            "cache_hit": self.cache_hit,
        }


class PronunciationPipeline:
    def __init__(
        self,
        dictionary: PronunciationDictionary | None = None,
        *,
        cache_dir: str | Path | None = None,
        ezafe: bool = True,
    ) -> None:
        self.dictionary = dictionary or PronunciationDictionary()
        self.cache_dir = Path(cache_dir) if cache_dir else None
        self.ezafe = ezafe
        self._memory: dict[str, dict] = {}
        if self.cache_dir:
            self.cache_dir.mkdir(parents=True, exist_ok=True)

    # --- cache ---------------------------------------------------------------
    def _cache_key(self, text: str, context: str | None) -> str:
        payload = json.dumps({"t": text, "c": context}, ensure_ascii=False)
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def _cache_get(self, key: str) -> dict | None:
        if key in self._memory:
            return self._memory[key]
        if self.cache_dir:
            path = self.cache_dir / f"{key}.json"
            if path.exists():
                return json.loads(path.read_text(encoding="utf-8"))
        return None

    def _cache_put(self, key: str, payload: dict) -> None:
        self._memory[key] = payload
        if self.cache_dir:
            (self.cache_dir / f"{key}.json").write_text(
                json.dumps(payload, ensure_ascii=False), encoding="utf-8"
            )

    # --- protection ---------------------------------------------------------
    def _protect(self, text: str) -> tuple[str, list[str]]:
        protected = protected_spans(text)
        tokens: list[str] = []
        if not protected:
            return text, tokens
        chars = list(text)
        for index, (start, end) in enumerate(protected):
            token = _sentinel(index)
            tokens.append(text[start:end])
            chars[start:end] = [token] + ["\x00"] * (end - start - 1)
        # Remove the filler NULs; the sentinel already occupies one position.
        return "".join(c for c in chars if c != "\x00"), tokens

    def _restore(self, text: str, tokens: list[str]) -> str:
        if not tokens:
            return text
        for index, token in enumerate(tokens):
            text = text.replace(_sentinel(index), token, 1)
        return text

    # --- main ----------------------------------------------------------------
    def process(self, text: str, context: str | None = None) -> PronunciationResult:
        if not text:
            return PronunciationResult(text, text, [], "", [], "", 1.0, [], False)

        key = self._cache_key(text, context)
        cached = self._cache_get(key)
        if cached is not None:
            cached["cache_hit"] = True
            return PronunciationResult(**cached)

        masked, tokens = self._protect(text)
        normalized = normalize_persian_digits(normalize_persian(masked))
        segments = segment_text(normalized)

        reading: list[dict[str, str]] = []
        phonemes: list[str] = []
        warnings: list[str] = []
        confidence = 1.0
        for segment in segments:
            # A run with no Persian letters (digits, punctuation, spaces) is not
            # a word; it is passed through as plain text, never as a phoneme.
            if segment.lang == "fa" and not segment.finglish and not PERSIAN_WORD_RE.search(segment.text):
                reading.append({"text": segment.text, "lang": "other", "phoneme": ""})
                continue
            if segment.lang == "fa":
                if segment.finglish:
                    persian, finglish_conf, finglish_warnings = finglish_to_persian(segment.text)
                    warnings.extend(finglish_warnings)
                    confidence = min(confidence, finglish_conf)
                    g2p: G2PResult = persian_g2p(
                        persian, dictionary=self.dictionary.as_phonetic_map(), ezafe=self.ezafe
                    )
                    reading.append(
                        {"text": segment.text, "lang": "fa", "phoneme": g2p.ipa}
                    )
                    phonemes.extend(g2p.ipa.split())
                    warnings.extend(g2p.warnings)
                    confidence = min(confidence, g2p.confidence)
                else:
                    g2p = persian_g2p(
                        segment.text,
                        dictionary=self.dictionary.as_phonetic_map(),
                        ezafe=self.ezafe,
                    )
                    reading.append({"text": segment.text, "lang": "fa", "phoneme": g2p.ipa})
                    phonemes.extend(g2p.phonemes)
                    warnings.extend(g2p.warnings)
                    confidence = min(confidence, g2p.confidence)
            elif segment.lang == "en":
                reading.append({"text": segment.text, "lang": "en", "phoneme": ""})
            else:
                reading.append({"text": segment.text, "lang": "other", "phoneme": ""})

        ssml = self._build_ssml(reading)
        ipa = " ".join(p for p in phonemes if p)
        normalized_out = self._restore(normalized, tokens)

        result = PronunciationResult(
            original=text,
            normalized=normalized_out,
            reading=reading,
            ipa=ipa,
            phonemes=[p for p in phonemes if p],
            ssml=self._restore(ssml, tokens),
            confidence=round(confidence, 3),
            warnings=list(dict.fromkeys(warnings)),
            cache_hit=False,
        )
        self._cache_put(key, result.to_dict())
        return result

    def process_many(self, texts: list[str], context: str | None = None) -> list[PronunciationResult]:
        return [self.process(text, context) for text in texts]

    # --- SSML ----------------------------------------------------------------
    def _build_ssml(self, reading: list[dict[str, str]]) -> str:
        parts: list[str] = ["<speak>"]
        for item in reading:
            text = item["text"]
            if item["lang"] == "fa":
                if item["phoneme"]:
                    parts.append(
                        f'<lang xml:lang="fa-IR"><phoneme alphabet="ipa" ph="{item["phoneme"]}">'
                        f"{text}</phoneme></lang>"
                    )
                else:
                    parts.append(f'<lang xml:lang="fa-IR">{text}</lang>')
            elif item["lang"] == "en":
                parts.append(f'<lang xml:lang="en-US">{text}</lang>')
            else:
                parts.append(text)
        parts.append("</speak>")
        return "".join(parts)
