"""Right-to-left / left-to-right safe layout for mixed Persian-English text.

Persian game strings often contain English proper nouns, numbers, format
placeholders or markup.  Naively rendering such a string in an RTL paragraph
scrambles the order.  The functions here insert Unicode *isolates* (U+2066 ..
U+2069) so every run keeps its own direction while the paragraph direction is
preserved.  Isolates are invisible, safe to store, and supported by modern
Windows/browser text stacks.
"""
from __future__ import annotations

import re

from .normalize import PERSIAN_RE

LRI = "\u2066"  # Left-to-Right Isolate
RLI = "\u2067"  # Right-to-Left Isolate
FSI = "\u2068"  # First Strong Isolate
PDI = "\u2069"  # Pop Directional Isolate
LRE = "\u202a"  # legacy embedding
RLE = "\u202b"
PDF = "\u202c"
BIDI_CHARS = set(LRI + RLI + FSI + PDI + LRE + RLE + PDF)

_LATIN_RE = re.compile(r"[A-Za-z]")
_PERSIAN_STRONG_RE = PERSIAN_RE


def strip_bidi(text: str) -> str:
    return "".join(ch for ch in text if ch not in BIDI_CHARS)


def _strong(ch: str) -> str | None:
    if _PERSIAN_STRONG_RE.match(ch):
        return "R"
    if _LATIN_RE.match(ch):
        return "L"
    return None


def _base_direction(text: str) -> str:
    for ch in text:
        direction = _strong(ch)
        if direction:
            return "rtl" if direction == "R" else "ltr"
    return "ltr"


def bidi_isolate(text: str) -> str:
    """Wrap each strong-directional run in a matching Unicode isolate.

    Neutral characters (spaces, punctuation, digits) are left between runs so
    they inherit direction from the surrounding context, which is the behaviour
    a native reader expects.
    """
    if not text:
        return text

    out: list[str] = []
    index = 0
    length = len(text)
    while index < length:
        direction = _strong(text[index])
        if direction is None:
            out.append(text[index])
            index += 1
            continue
        end = index
        while end < length and _strong(text[end]) == direction:
            end += 1
        run = text[index:end]
        if direction == "R":
            out.append(RLI + run + PDI)
        else:
            out.append(LRI + run + PDI)
        index = end
    return "".join(out)


def html_rtl(text: str, lang: str = "fa") -> str:
    """HTML wrapper used for subtitles/UI previews (explicit RTL paragraph)."""
    return f'<span dir="rtl" lang="{lang}">{text}</span>'


def rtl_embed(text: str) -> str:
    """Legacy RLE/PDF embedding for engines without isolate support."""
    return RLE + text + PDF


def layout_for_display(text: str, *, base_rtl: bool | None = None) -> str:
    """Convenience helper: bidi isolates plus an explicit base direction mark."""
    base = _base_direction(text) if base_rtl is None else ("rtl" if base_rtl else "ltr")
    isolated = bidi_isolate(text)
    return (RLE if base == "rtl" else LRE) + isolated + PDF
