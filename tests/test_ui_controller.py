from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from modcore.settings import SettingsStore
from ui.controller import ConfigController


class ConfigControllerTests(unittest.TestCase):
    def test_ui_controller_preserves_omitted_axis(self):
        with tempfile.TemporaryDirectory() as temp:
            store = SettingsStore(Path(temp) / "settings.json")
            controller = ConfigController(store)
            controller.set_audio("fa_dub")
            saved = controller.set_text("en")
            self.assertEqual((saved.text_lang, saved.audio_lang), ("en", "fa_dub"))
            saved = controller.apply("fa", "en")
            self.assertEqual((saved.text_lang, saved.audio_lang), ("fa", "en"))
            self.assertEqual(len(controller.combinations()), 4)


if __name__ == "__main__":
    unittest.main()
