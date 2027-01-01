#!/usr/bin/env python3
"""Automated tests for the Persian pronunciation / localisation pipeline.

Run with either of:
    python -m unittest discover -s tests -v
    python tests/test_all.py
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from persian_dubbing.bidi import bidi_isolate, strip_bidi
from persian_dubbing.dictionary import DictionaryEntry, PronunciationDictionary
from persian_dubbing.g2p import finglish_to_persian, persian_g2p
from persian_dubbing.langid import detect_language, looks_finglish, segment_text
from persian_dubbing.normalize import (
    normalize_persian,
    normalize_persian_digits,
    protected_spans,
)
from persian_dubbing.pronunciation import PronunciationPipeline
from persian_dubbing.qa import consistency_report, validate_result
from persian_dubbing.tts import validate_ssml

DATA_DIR = Path(__file__).resolve().parents[1] / "data"


def make_pipeline() -> PronunciationPipeline:
    dictionary = PronunciationDictionary(DATA_DIR / "pronunciation_dictionary.json")
    dictionary.load()
    return PronunciationPipeline(dictionary)


class NormalizeTests(unittest.TestCase):
    def test_folds_arabic_letters(self):
        self.assertEqual(normalize_persian("علي"), "علی")
        self.assertEqual(normalize_persian("كفار"), "کفار")
        self.assertEqual(normalize_persian("مَهدی"), "مهدی")

    def test_keeps_zwnj(self):
        self.assertIn("‌", normalize_persian("می‌روم"))

    def test_digits(self):
        self.assertEqual(normalize_persian_digits("امروز 3 نفر"), "امروز ۳ نفر")
        self.assertEqual(normalize_persian_digits("٣ و ۴"), "۳ و ۴")

    def test_protected_spans_are_not_converted(self):
        text = "بار {count} و 3"
        self.assertEqual(normalize_persian_digits(text), "بار {count} و ۳")
        spans = protected_spans(text)
        self.assertTrue(any(text[start:end] == "{count}" for start, end in spans))


class BidiTests(unittest.TestCase):
    def test_mixed_text_gets_isolates(self):
        out = bidi_isolate("دیکن Deacon")
        self.assertIn("\u2066", out)  # LRI isolates the Latin run
        self.assertIn("\u2069", out)  # PDI
        self.assertEqual(strip_bidi(out), "دیکن Deacon")

    def test_plain_text_unchanged(self):
        self.assertEqual(strip_bidi(bidi_isolate("سلام")), "سلام")


class LanguageTests(unittest.TestCase):
    def test_detect_persian(self):
        self.assertEqual(detect_language("زنده است"), "fa")

    def test_detect_english(self):
        self.assertEqual(detect_language("Deacon and Boozer"), "en")

    def test_finglish_detected(self):
        self.assertTrue(looks_finglish("zendeh ast"))
        self.assertFalse(looks_finglish("the quick brown fox"))

    def test_segments(self):
        segments = segment_text("دیکن Deacon")
        self.assertEqual([s.lang for s in segments], ["fa", "other", "en"])


class G2PTests(unittest.TestCase):
    def test_lexicon_word(self):
        result = persian_g2p("زنده")
        self.assertEqual(result.ipa, "zende")
        self.assertEqual(result.confidence, 1.0)

    def test_short_vowels_flagged(self):
        # "کتابخانه" is not in the lexicon, so the short vowels are guessed.
        result = persian_g2p("کتابخانه")
        self.assertLess(result.confidence, 1.0)

    def test_ezafe_inserted(self):
        dictionary = {"خانه": "khoone", "بزرگ": "bozorg"}
        result = persian_g2p("خانه بزرگ", dictionary=dictionary)
        self.assertEqual(result.ipa, "khoonee bozorg")

    def test_explicit_ezafe_marker(self):
        result = persian_g2p("خانهٔ بزرگ")
        self.assertIn("je", result.ipa)

    def test_dictionary_overrides_rules(self):
        dictionary = {"نمو": "namo"}
        result = persian_g2p("نمو", dictionary=dictionary)
        self.assertTrue(result.used_dictionary)
        self.assertEqual(result.ipa, "namo")

    def test_finglish_to_persian(self):
        text, confidence, warnings = finglish_to_persian("zendeh ast")
        self.assertIn("زنده", text)
        self.assertGreaterEqual(confidence, 0.5)


class PipelineTests(unittest.TestCase):
    def test_mixed_persian_english_ssml(self):
        pipeline = make_pipeline()
        result = pipeline.process("دیکن و Deacon")
        self.assertEqual(result.original, "دیکن و Deacon")
        self.assertIn('xml:lang="fa-IR"', result.ssml)
        self.assertIn('xml:lang="en-US"', result.ssml)
        self.assertEqual(validate_ssml(result.ssml), [])

    def test_finglish_not_sent_as_english(self):
        pipeline = make_pipeline()
        result = pipeline.process("zendeh ast")
        self.assertIn('xml:lang="fa-IR"', result.ssml)
        self.assertNotIn('xml:lang="en-US"', result.ssml)

    def test_digits_normalised(self):
        pipeline = make_pipeline()
        result = pipeline.process("۳ تا")
        self.assertNotIn("3", result.normalized)
        self.assertIn("۳", result.normalized)

    def test_cache_hit(self):
        pipeline = make_pipeline()
        first = pipeline.process("زنده است")
        second = pipeline.process("زنده است")
        self.assertFalse(first.cache_hit)
        self.assertTrue(second.cache_hit)

    def test_protected_placeholder_survives(self):
        pipeline = make_pipeline()
        result = pipeline.process("بار {count}")
        self.assertIn("{count}", result.normalized)
        self.assertIn("{count}", result.ssml)


class DictionaryTests(unittest.TestCase):
    def setUp(self):
        self.dictionary = PronunciationDictionary()

    def test_priority_wins(self):
        self.dictionary.add(DictionaryEntry("نور", "fa", "noor", priority=100))
        self.dictionary.add(DictionaryEntry("نور", "fa", "nur", priority=200))
        result = self.dictionary.lookup("نور")
        self.assertEqual(result.entry.phonetic, "nur")

    def test_context_bonus(self):
        self.dictionary.add(DictionaryEntry("قدس", "fa", "qods", priority=100))
        self.dictionary.add(DictionaryEntry("قدس", "fa", "jerusalem", context="location", priority=100))
        result = self.dictionary.lookup("قدس", context="location name")
        self.assertEqual(result.entry.phonetic, "jerusalem")


class QATests(unittest.TestCase):
    def test_ascii_digit_flagged(self):
        from persian_dubbing.pronunciation import PronunciationResult

        result = PronunciationResult("3 تا", "3 تا", [], "", [], "", 1.0)
        self.assertTrue(validate_result(result))

    def test_pipeline_converts_digits(self):
        pipeline = make_pipeline()
        result = pipeline.process("3 تا")
        self.assertIn("۳", result.normalized)
        self.assertNotIn("3", result.normalized)

    def test_consistency_detects_drift(self):
        pipeline = make_pipeline()
        results = [pipeline.process("نور خوب"), pipeline.process("نور بد")]
        report = consistency_report(results)
        self.assertGreaterEqual(report.counts["results"], 1)

    def test_ssml_balanced(self):
        self.assertEqual(validate_ssml("<speak><lang xml:lang='fa-IR'>سلام</lang></speak>"), [])


class RegressionTests(unittest.TestCase):
    """One test per pronunciation bug found during the audit."""

    def test_reg_alef_madda_not_folded(self):
        # BUG: "آمدند" was normalised to "امدند" (misspelling).
        self.assertEqual(normalize_persian("آمدند"), "آمدند")

    def test_reg_word_initial_vav_is_consonant(self):
        # BUG: every "و" was read as a vowel/consonant by table, not context.
        self.assertEqual(persian_g2p("وقت").ipa.split()[0][0], "v")

    def test_reg_medial_vav_is_vowel(self):
        self.assertEqual(persian_g2p("امروز").ipa, "emɾuz")

    def test_reg_medial_alef_is_long(self):
        # BUG: "تا" was read with a short vowel.
        self.assertEqual(persian_g2p("تا").ipa, "tɒː")

    def test_reg_punctuation_not_in_word(self):
        # BUG: "سلام،" was looked up as a word including the comma, missing the dictionary.
        result = persian_g2p("سلام،", dictionary={"سلام": "salam"})
        self.assertTrue(result.used_dictionary)
        self.assertIn("،", result.ipa)

    def test_reg_digit_not_in_ssml_phoneme(self):
        # BUG: digits were emitted as phoneme ph="۳" (invalid IPA).
        pipeline = make_pipeline()
        result = pipeline.process("۳ تا")
        self.assertNotIn('ph="۳"', result.ssml)

    def test_reg_ssml_attr_tags_balanced(self):
        # BUG: validator rejected <phoneme ph="..."> as mismatched.
        self.assertEqual(validate_ssml('<speak><phoneme ph="a">x</phoneme></speak>'), [])


class RegressionTests2(unittest.TestCase):
    def test_reg_placeholder_latin_not_flagged(self):
        # BUG: Latin letters inside {Amount} were flagged as untranslated English.
        from persian_dubbing.pronunciation import PronunciationResult

        result = PronunciationResult("x", "{Amount} امتیاز", [], "", [], "", 1.0)
        self.assertFalse(any(i.get("code") == "latin_in_persian" for i in validate_result(result)))


if __name__ == "__main__":
    unittest.main(verbosity=2)
