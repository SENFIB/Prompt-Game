"""Segment-level language detection for mixed Persian / English / Finglish text.

The detector is intentionally conservative: a Latin run is only called
"Finglish" when it looks like Persian written in Latin letters (see
:mod:`persian_dubbing.g2p`).  Otherwise Latin runs are treated as English so an
English TTS voice is never applied to Persian words.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from .normalize import PERSIAN_RE, persian_ratio

# Latin clusters that are essentially never used in Finglish transliteration.
_ENGLISH_ONLY = re.compile(
    r"\b(the|and|you|with|that|this|from|have|are|but|not|for|what|when|where|"
    r"which|their|there|about|would|could|should|into|your|been|were|said|"
    r"english|hello|thanks|please|yes|no|okay|ok)\b",
    re.IGNORECASE,
)
# Very common Finglish spellings.  A single hit is a strong signal.
_FINGLISH_HINT = re.compile(
    r"\b(che|chera|khob|khub|mamnoon|mamnun|merci|merci|lotfan|lotfan|basho|"
    r"zendeh|zende|zendegi|dost|dust|khoda|khodah|inja|onja|kojaj|koja|"
    r"chi|chie|chi|chetori|chetor|shom|a|shoma|man|to|oo|oon|migan|"
    r"baba|baba|madare|baraye|bedun|bedoon|beki|alam|alan|hale|hale|"
    r"salam|khodahafez|khodahafiz|khahesh|ghaza|ghazay|nan|nane|"
    r"bale|na|are|vali|amma|chetor|chetori|khodan|parvan|parvaneh)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Segment:
    text: str
    lang: str  # "fa" | "en" | "other"
    finglish: bool = False


def detect_language(text: str) -> str:
    """Return ``fa``, ``en`` or ``other`` for a whole string."""
    if not text.strip():
        return "other"
    ratio = persian_ratio(text)
    if ratio >= 0.5:
        return "fa"
    if PERSIAN_RE.search(text):
        return "fa"
    if looks_finglish(text):
        return "fa"
    if re.search(r"[A-Za-z]", text):
        return "en"
    return "other"


def looks_finglish(text: str) -> bool:
    """Heuristic: does this Latin text look like Persian transliteration?"""
    if not text or not re.search(r"[A-Za-z]", text):
        return False
    if PERSIAN_RE.search(text):  # already Persian script
        return False
    if _ENGLISH_ONLY.search(text):
        return False
    # Persian phonotactics: long vowels written double, "kh/gh/sh/ch/zh",
    # frequent "a/e/o" short vowels and word-final "eh/ast".
    score = 0
    if _FINGLISH_HINT.search(text):
        score += 2
    if re.search(r"\b(kh|gh|sh|ch|zh|aa|ee|oo|eh|ast|ham|din|gi)\b", text, re.IGNORECASE):
        score += 1
    # Latin words with no vowel are unlikely English but common in Finglish
    # only in abbreviations; treat as weak evidence.
    words = re.findall(r"[A-Za-z]+", text)
    if words and all(len(w) >= 3 for w in words) and score >= 1:
        return True
    return score >= 2


def segment_text(text: str) -> list[Segment]:
    """Split text into runs, tagging each run with a language.

    Persian-script runs are ``fa``.  Latin runs are ``fa`` (finglish) when the
    heuristic fires, else ``en``.  Everything else is ``other``.
    """
    segments: list[Segment] = []
    for match in re.finditer(r"[؀-ۿ]+|[A-Za-z]+|[^؀-ۿA-Za-z]+", text):
        run = match.group(0)
        if PERSIAN_RE.match(run):
            segments.append(Segment(run, "fa", False))
        elif re.match(r"[A-Za-z]", run):
            finglish = looks_finglish(run)
            segments.append(Segment(run, "fa" if finglish else "en", finglish))
        else:
            segments.append(Segment(run, "other", False))
    return segments
