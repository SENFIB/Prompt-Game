"""Persian dubbing and text-localization toolkit for Days Gone (DGR).

The package is deliberately dependency-free (Python standard library only) so it
can run on a locked-down Windows gaming PC without installing anything.

Public API
----------
normalize          Persian Unicode normalisation and digit conversion
bidi               RTL/LTR safe layout for mixed Persian/English text
langid             per-segment language detection (Persian / English / Finglish)
g2p                rule-based Persian and Finglish grapheme-to-phoneme
dictionary         persistent, editable pronunciation dictionary
pronunciation      the preprocessing pipeline that ties the above together
tts                SSML/phoneme emission and pronunciation QA
locres             reader/writer for Days Gone legacy .locres files
"""

from .normalize import normalize_persian, normalize_persian_digits, protected_spans
from .bidi import bidi_isolate, html_rtl
from .langid import detect_language, segment_text, looks_finglish
from .g2p import persian_g2p, finglish_to_persian
from .dictionary import PronunciationDictionary
from .pronunciation import PronunciationPipeline, PronunciationResult

__all__ = [
    "normalize_persian",
    "normalize_persian_digits",
    "protected_spans",
    "bidi_isolate",
    "html_rtl",
    "detect_language",
    "segment_text",
    "looks_finglish",
    "persian_g2p",
    "finglish_to_persian",
    "PronunciationDictionary",
    "PronunciationPipeline",
    "PronunciationResult",
]

__version__ = "2.0.0"
