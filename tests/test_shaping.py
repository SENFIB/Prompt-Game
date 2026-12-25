from __future__ import annotations

import random
import unittest

from modcore import shaping

try:
    from bidi.algorithm import get_display
except ImportError:  # pragma: no cover - minimal installation
    get_display = None


SAMPLES = [
    "سلام دنیا",
    "سرعت ۱۲۰ کیلومتر بر ساعت",
    "منوی اصلی",
    "پلیس: توقف کنید!",
    "۱۰٪ تخفیف",
    "خودروهای پلیس و رقیبان",
    "بازگشت به منو",
    "تنظیمات سرعت و کنترل",
    "کنسول پلیس: مظنون متوقف شد",
    "برنده شدید!",
    "NFS Hot Pursuit",
    "سرعت شما: ۳۲۰ کیلومتر",
    "Hello سلام",
    "سلام Hello",
    "123 سلام",
    "سلام 123",
    "(سلام)",
    "سلام (دنیا)",
    "10%",
    "سلام 10% دنیا",
    "سرعت: 120 کیلومتر",
]


class ShapingTests(unittest.TestCase):
    def test_fallback_bidi_matches_reference_on_same_reshaped_input(self):
        if get_display is None:
            self.skipTest("python-bidi is optional")
        for sample in SAMPLES:
            with self.subTest(sample=sample):
                shaped = shaping._reshape_fallback(sample)
                self.assertEqual(
                    get_display(shaped), shaping._bidi_reorder_fallback(shaped)
                )

    def test_core_fallback_matches_library_reshaper(self):
        if not shaping._HAVE_LIBS:
            self.skipTest("optional reshaper is not installed")
        for sample in SAMPLES + ["سلام\u200cدنیا", "س\u200dل", "سَلام"]:
            with self.subTest(sample=sample):
                self.assertEqual(
                    shaping._lib_reshape(sample), shaping._reshape_fallback(sample)
                )

    def test_full_pipeline_core_samples(self):
        if not shaping._HAVE_LIBS:
            self.skipTest("optional backend is not installed")
        for sample in SAMPLES:
            with self.subTest(sample=sample):
                self.assertEqual(
                    shaping.shape_logical_to_visual(sample),
                    shaping.shape_logical_to_visual(sample, force_fallback=True),
                )

    def test_latin_and_persian_digits_keep_their_internal_order(self):
        self.assertEqual(
            shaping.shape_logical_to_visual("NFS Hot Pursuit", force_fallback=True),
            "NFS Hot Pursuit",
        )
        visual = shaping.shape_logical_to_visual("سرعت ۱۲۰", force_fallback=True)
        self.assertIn("۱۲۰", visual)
        self.assertNotIn("۰۲۱", visual)

    def test_explicit_controls_require_full_backend(self):
        with self.assertRaises(ValueError):
            shaping._bidi_reorder_fallback("سلام \u202eدنیا")

    def test_rtl_classification_does_not_treat_digits_as_letters(self):
        self.assertFalse(shaping.is_rtl_char("۱"))
        self.assertFalse(shaping.is_rtl_char("%"))
        self.assertTrue(shaping.is_rtl_char("س"))

    def test_sequential_zwj_and_mark_cases(self):
        if not shaping._HAVE_LIBS:
            self.skipTest("optional reshaper is not installed")
        for sample in ("س\u200d", "\u200dس", "س\u200dر\u200dع", "س\u200d\u064eل"):
            with self.subTest(sample=sample):
                self.assertEqual(shaping._lib_reshape(sample), shaping._reshape_fallback(sample))

    def test_deterministic_mixed_text_bidi_sample(self):
        if get_display is None:
            self.skipTest("python-bidi is optional")
        randomizer = random.Random(7)
        alphabet = list("ابتثجچحخدذرزژسشصضطظعغفقکگلمنوهیپABCxyz0123456789 :!%().,")
        alphabet += ["\u06f1", "\u06f2", "\u200c"]
        for _ in range(250):
            sample = "".join(randomizer.choice(alphabet) for _ in range(randomizer.randint(1, 35)))
            shaped = shaping._reshape_fallback(sample)
            self.assertEqual(get_display(shaped), shaping._bidi_reorder_fallback(shaped))


if __name__ == "__main__":
    unittest.main()
