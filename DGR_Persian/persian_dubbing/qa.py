"""Automatic pronunciation QA.

The checks are structural and conservative: they surface *candidates* for human
review, they never claim that a phonetic conversion is linguistically correct.
"""
from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, field

from .normalize import ASCII_DIGIT_RE, ASCII_LETTER_RE, PERSIAN_RE
from .pronunciation import PronunciationResult


@dataclass
class QAReport:
    issues: list[dict[str, str]] = field(default_factory=list)
    counts: dict[str, int] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return not self.issues


def validate_result(result: PronunciationResult) -> list[dict[str, str]]:
    issues: list[dict[str, str]] = []
    text = result.normalized

    if result.confidence < 0.7:
        issues.append(
            {"code": "low_confidence", "message": f"confidence {result.confidence}"}
        )
    if "�" in text:
        issues.append({"code": "replacement_char", "message": "U+FFFD present"})
    if "\x00" in text:
        issues.append({"code": "nul_char", "message": "NUL present"})

    # Persian script should not still contain Latin letters (except protected
    # spans, which are restored verbatim by design).
    from .normalize import is_protected, protected_spans

    spans = protected_spans(text)
    for match in ASCII_LETTER_RE.finditer(text):
        if is_protected(match.start(), spans):
            continue
        issues.append(
            {
                "code": "latin_in_persian",
                "message": f"Latin {match.group(0)!r} at {match.start()}",
            }
        )
        break

    # Digits that survived outside protected spans are a localisation bug.
    if ASCII_DIGIT_RE.search(text):
        issues.append({"code": "ascii_digit", "message": "ASCII digit present"})

    if not result.ipa and PERSIAN_RE.search(text):
        issues.append({"code": "missing_phonemes", "message": "no phonemes produced"})

    return issues


def consistency_report(results: list[PronunciationResult]) -> QAReport:
    """Detect the same word being pronounced differently across scenes."""
    seen: dict[str, set[str]] = defaultdict(set)
    examples: dict[str, list[str]] = defaultdict(list)
    for result in results:
        for item in result.reading:
            if item["lang"] != "fa" or not item["phoneme"]:
                continue
            for word, phoneme in _word_phonemes(item["text"], item["phoneme"]):
                seen[word].add(phoneme)
                examples[word].append(result.original)

    issues: list[dict[str, str]] = []
    for word, phonemes in sorted(seen.items()):
        if len(phonemes) > 1:
            issues.append(
                {
                    "code": "inconsistent_pronunciation",
                    "word": word,
                    "phonemes": " | ".join(sorted(phonemes)),
                    "examples": " || ".join(examples[word][:3]),
                }
            )
    return QAReport(
        issues=issues,
        counts={
            "results": len(results),
            "words": len(seen),
            "inconsistent": len(issues),
        },
    )


def _word_phonemes(text: str, phoneme: str) -> list[tuple[str, str]]:
    """Approximate alignment of Persian words to phoneme chunks.

    Phoneme chunks are space-joined only when the G2P produced them; for a
    joined IPA string we fall back to treating the whole segment as one unit.
    """
    words = re.findall(r"[؀-ۿ]+", text)
    chunks = phoneme.split()
    if len(chunks) == len(words):
        return list(zip(words, chunks))
    return [(w, phoneme) for w in words]


def full_report(results: list[PronunciationResult]) -> dict:
    per_result = [validate_result(result) for result in results]
    consistency = consistency_report(results)
    return {
        "results": len(results),
        "results_with_issues": sum(1 for issues in per_result if issues),
        "issue_count": sum(len(issues) for issues in per_result),
        "consistency": consistency.counts,
        "consistency_issues": consistency.issues,
        "detail": per_result,
    }
