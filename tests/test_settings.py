from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from modcore.settings import (
    LanguageSettings,
    SettingsError,
    SettingsStore,
    all_language_combinations,
)


class SettingsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "nested" / "settings.json"
        self.store = SettingsStore(self.path)

    def tearDown(self):
        self.temp.cleanup()

    def test_all_four_combinations_are_independent(self):
        combinations = {(x.text_lang, x.audio_lang) for x in all_language_combinations()}
        self.assertEqual(
            combinations,
            {("fa", "fa_dub"), ("fa", "en"), ("en", "fa_dub"), ("en", "en")},
        )

    def test_setters_do_not_cross_change_and_persist(self):
        saved = self.store.set_audio_lang("fa_dub")
        self.assertEqual((saved.text_lang, saved.audio_lang), ("fa", "fa_dub"))
        saved = self.store.set_text_lang("en")
        self.assertEqual((saved.text_lang, saved.audio_lang), ("en", "fa_dub"))
        # A new store instance simulates a later game/session.
        reloaded = SettingsStore(self.path).load()
        self.assertEqual((reloaded.text_lang, reloaded.audio_lang), ("en", "fa_dub"))
        saved = self.store.set_audio_lang("en")
        self.assertEqual((saved.text_lang, saved.audio_lang), ("en", "en"))

    def test_explicit_update_validates_before_writing(self):
        self.store.save(LanguageSettings("fa", "en"))
        with self.assertRaises(SettingsError):
            self.store.update(text_lang="en", audio_lang="not-a-language")
        self.assertEqual(self.store.load(), LanguageSettings("fa", "en"))

    def test_invalid_json_is_not_silently_reset(self):
        self.path.parent.mkdir(parents=True)
        self.path.write_text("not json", encoding="utf-8")
        with self.assertRaises(SettingsError):
            self.store.load()


if __name__ == "__main__":
    unittest.main()
