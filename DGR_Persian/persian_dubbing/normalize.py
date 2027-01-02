"""Persian Unicode normalisation, digit conversion and protected-span handling.

Nothing in this module performs translation.  It only puts already-Persian text
into one canonical form so that downstream G2P, QA and rendering are stable.
"""
from __future__ import annotations

import re
import unicodedata
from typing import Iterable

# --- character classes -------------------------------------------------------
# Broad "contains Persian/Arabic script" test (includes digits and punctuation).
PERSIAN_RE = re.compile(r"[؀-ۿݐ-ݿࢠ-ࣿ]")
ASCII_DIGIT_RE = re.compile(r"[0-9]")
ASCII_LETTER_RE = re.compile(r"[A-Za-z]")
PERSIAN_DIGIT_RE = re.compile(r"[٠-٩۰-۹]")

# A *word* is a run of Persian letters only.  Digits, Arabic comma/semicolon,
# question mark and other punctuation must not be swallowed into a word, or the
# dictionary lookup and G2P would miss (e.g. "سلام،" != "سلام").
def _build_persian_letter_class() -> str:
    letters: list[str] = []
    for start, end in ((0x0600, 0x0700), (0x0750, 0x0780), (0x08A0, 0x0900)):
        for code in range(start, end):
            ch = chr(code)
            if PERSIAN_RE.match(ch) and unicodedata.category(ch).startswith("L"):
                letters.append(ch)
    # hamza above (ezafe marker) and ZWNJ (morpheme boundary) are word-internal.
    letters.extend(["ٔ", "‌"])
    return "".join(sorted(set(letters)))


_PERSIAN_LETTER_CLASS = _build_persian_letter_class()
PERSIAN_LETTER_RE = re.compile("[" + re.escape(_PERSIAN_LETTER_CLASS) + "]")
PERSIAN_WORD_RE = re.compile("[" + re.escape(_PERSIAN_LETTER_CLASS) + "]+")

# Arabic / Persian presentation forms that must be folded to the Persian letter.
_CHAR_MAP = {
    # Arabic yeh and its variants -> Persian yeh
    "ي": "ی",
    "ى": "ی",
    "ې": "ی",
    "ٴ": "ی",
    # Arabic kaf and its variants -> Persian kaf
    "ك": "ک",
    # Arabic marbuta / hah
    "ة": "ه",
    "ۀ": "ه",
    # hamza carriers -> plain alef (conservative: keeps the vowel letter)
    "أ": "ا",
    "إ": "ا",
    "ٱ": "ا",
    # NOTE: "آ" (alef with madda) is deliberately NOT folded to "ا".  It is a
    # distinct, correct spelling in game text (آمدند، آب، آتش) and folding it
    # would produce visible misspellings in the UI.  G2P reads it natively.
    "ٓ": "",  # maddah
    # U+0654 (hamza above) is intentionally preserved: it marks the explicit
    # ezafe in words such as "خانهٔ".
    "ٕ": "",  # hamza below
    # tatweel / kashida
    "ـ": "",
    # Arabic qaf -> Persian qaf is the same code point; keep.
    # NB: "گ" and "چ" etc. are already Persian-specific.
}

# Arabic harakat and other combining marks that are normally dropped in Persian
# UI text but kept out of phonetics.  U+0654 (hamza above) is deliberately NOT in
# the set: it marks the explicit ezafe in words such as "خانهٔ" and carries
# meaning.
_DIACRITIC_SET = {
    chr(code)
    for code in (
        0x064B, 0x064C, 0x064D, 0x064E, 0x064F, 0x0650,
        0x0651, 0x0652, 0x0653, 0x0655, 0x0656, 0x0670,
    )
}

# --- protected spans ---------------------------------------------------------
PLACEHOLDER_RE = re.compile(r"\{[^{}]*\}")
TAG_RE = re.compile(r"<[^>]*>")
MARKER_RE = re.compile(r"@@[^@\n]*@@")
CODE_RE = re.compile(r"\\(?:u[0-9A-Fa-f]{4}|n|r|t|[\\\"'])")
PROTECTED_PATTERNS = (PLACEHOLDER_RE, TAG_RE, MARKER_RE, CODE_RE)

# Persian digits (U+06F0..U+06F9).  Arabic-Indic (U+0660..) and extended
# Arabic-Indic (U+06F0..) are both mapped onto the Persian set.
_PERSIAN_DIGITS = "۰۱۲۳۴۵۶۷۸۹"
_DIGIT_MAP = str.maketrans(
    {
        **{str(i): _PERSIAN_DIGITS[i] for i in range(10)},
        **{chr(0x0660 + i): _PERSIAN_DIGITS[i] for i in range(10)},
        **{chr(0x06F0 + i): _PERSIAN_DIGITS[i] for i in range(10)},
    }
)


def protected_spans(text: str) -> list[tuple[int, int]]:
    """Return merged [start, end) spans that must never be translated or altered."""
    spans: list[tuple[int, int]] = []
    for pattern in PROTECTED_PATTERNS:
        spans.extend(m.span() for m in pattern.finditer(text))
    spans.sort()
    merged: list[tuple[int, int]] = []
    for start, end in spans:
        if merged and start < merged[-1][1]:
            merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
        else:
            merged.append((start, end))
    return merged


def is_protected(index: int, spans: Iterable[tuple[int, int]]) -> bool:
    return any(start <= index < end for start, end in spans)


def normalize_persian(
    text: str,
    *,
    fold_letters: bool = True,
    strip_diacritics: bool = True,
    strip_tatweel: bool = True,
) -> str:
    """Canonicalise Persian text without changing its meaning.

    - folds Arabic ي/ك/ة/ى and hamza carriers to their Persian equivalents
    - removes Arabic harakat and tatweel (kashida) by default
    - keeps ZWNJ (U+200C), which carries meaning in Persian (e.g. می‌روم)
    """
    if not text:
        return text
    out: list[str] = []
    for ch in text:
        if strip_diacritics and ch in _DIACRITIC_SET:
            continue
        if strip_tatweel and ch == "ـ":
            continue
        if fold_letters:
            ch = _CHAR_MAP.get(ch, ch)
        out.append(ch)
    return "".join(out)


def normalize_persian_digits(text: str, *, protect: bool = True) -> str:
    """Convert ASCII and Arabic-Indic digits to Persian digits.

    Protected spans (placeholders, markup, escape sequences) are left untouched so
    game format strings such as ``{count}`` or ``\\n`` keep working.
    """
    if not text:
        return text
    spans = protected_spans(text) if protect else []
    chars = list(text)
    for index, ch in enumerate(chars):
        if is_protected(index, spans):
            continue
        chars[index] = ch.translate(_DIGIT_MAP)
    return "".join(chars)


def strip_ltr_marks(text: str) -> str:
    """Remove explicit bidirectional formatting characters."""
    return "".join(
        ch
        for ch in text
        if ch not in "\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069"
    )


def has_persian(text: str) -> bool:
    return bool(PERSIAN_RE.search(text))


def persian_ratio(text: str) -> float:
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return 0.0
    return sum(1 for c in letters if PERSIAN_RE.match(c)) / len(letters)
