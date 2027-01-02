#!/usr/bin/env python3
"""Generate a before/after pronunciation report for representative examples.

This is the reproducible "compare" step: it shows the original text, the
normalised text, the phonetic reading and the SSML that would be sent to TTS.
It does not synthesise audio; Arena's generate_speech is used for that.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from persian_dubbing.dictionary import PronunciationDictionary
from persian_dubbing.pronunciation import PronunciationPipeline

EXAMPLES = [
    ("زنده است", "Persian, written without ezafe/ZWNJ"),
    ("زنده‌ام", "Persian with ZWNJ"),
    ("خانهٔ بزرگ", "Persian ezafe with explicit hamza"),
    ("دیکن بوزر", "proper nouns / character names"),
    ("Deacon and Boozer", "English proper nouns (must stay English)"),
    ("zendeh ast", "Finglish: must not be sent to an English voice raw"),
    ("من ۳ تا کتاب دارم", "ASCII digits must become Persian digits"),
    ("سلام، دیکن. امروز ۲ نفر آمدند.", "mixed digits and punctuation"),
]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dictionary", type=Path, default=Path(__file__).resolve().parents[1] / "data" / "pronunciation_dictionary.json")
    parser.add_argument("--output", type=Path, default=Path("pronunciation_samples.json"))
    args = parser.parse_args()

    dictionary = PronunciationDictionary(args.dictionary)
    dictionary.load()
    pipeline = PronunciationPipeline(dictionary)

    rows = []
    for text, note in EXAMPLES:
        result = pipeline.process(text)
        rows.append({**result.to_dict(), "note": note})

    payload = {"examples": rows, "dictionary_entries": len(dictionary)}
    args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    for row in rows:
        print(f"• {row['original']}")
        print(f"    normalized: {row['normalized']}")
        print(f"    ipa:        {row['ipa']}")
        print(f"    confidence: {row['confidence']}  warnings: {row['warnings']}")
        print(f"    ssml:       {row['ssml']}")
    print(f"\nWrote {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
