from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from modcore.game import sha256_file
from modcore.installer import InstallError, uninstall
from modcore.language_modes import switch_mode
from tests.test_game import make_fake_exe


class LanguageModeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name)
        self.game = self.base / "game"
        self.game.mkdir()
        make_fake_exe(self.game / "NFS11Remastered.exe")
        (self.game / "GAMELOGIC").mkdir()
        self.text = self.game / "GAMELOGIC" / "text.bin"
        self.dialogue = self.game / "GAMELOGIC" / "dialogue.sps"
        self.engine = self.game / "GAMELOGIC" / "engine.sps"
        self.text.write_bytes(b"original text")
        self.dialogue.write_bytes(b"original dialogue")
        self.engine.write_bytes(b"original engine")
        self.package = self.base / "package"
        self.package.mkdir()
        (self.package / "fa.txt").write_bytes(b"persian text")
        (self.package / "fa.sps").write_bytes(b"persian dialogue")
        self.manifest = self.package / "language_modes.json"
        self.write_manifest()

    def tearDown(self):
        self.temp.cleanup()

    def file_entry(self, source: str, target: str):
        return {
            "source": source,
            "target": target,
            "sha256": sha256_file(self.package / source),
            "target_sha256": sha256_file(self.game / target),
        }

    def write_manifest(self):
        text_entry = self.file_entry("fa.txt", "GAMELOGIC/text.bin")
        dialogue_entry = self.file_entry("fa.sps", "GAMELOGIC/dialogue.sps")
        value = {
            "schema_version": 1,
            "kind": "hpr-language-modes",
            "game": {"sha256": sha256_file(self.game / "NFS11Remastered.exe")},
            "modes": [
                {"id": "en_en", "text_lang": "en", "audio_lang": "en", "files": []},
                {"id": "fa_en", "text_lang": "fa", "audio_lang": "en", "files": [text_entry]},
                {"id": "en_fa_dub", "text_lang": "en", "audio_lang": "fa_dub", "files": [dialogue_entry]},
                {
                    "id": "fa_fa_dub",
                    "text_lang": "fa",
                    "audio_lang": "fa_dub",
                    "files": [text_entry, dialogue_entry],
                },
            ],
        }
        self.manifest.write_text(json.dumps(value), encoding="utf-8")

    def switch(self, mode: str):
        return switch_mode(self.manifest, self.game, mode, apply=True)

    def test_all_four_modes_switch_independently_and_preserve_other_audio(self):
        original_text = self.text.read_bytes()
        original_dialogue = self.dialogue.read_bytes()
        original_engine = self.engine.read_bytes()

        dry_run = switch_mode(self.manifest, self.game, "fa_en")
        self.assertEqual(dry_run["status"], "dry_run")
        self.assertEqual(self.text.read_bytes(), original_text)

        receipt = self.switch("fa_en")
        self.assertEqual((receipt["text_lang"], receipt["audio_lang"]), ("fa", "en"))
        self.assertEqual(self.text.read_bytes(), b"persian text")
        self.assertEqual(self.dialogue.read_bytes(), original_dialogue)
        self.assertEqual(self.engine.read_bytes(), original_engine)

        receipt = self.switch("en_fa_dub")
        self.assertEqual((receipt["text_lang"], receipt["audio_lang"]), ("en", "fa_dub"))
        self.assertEqual(self.text.read_bytes(), original_text)
        self.assertEqual(self.dialogue.read_bytes(), b"persian dialogue")
        self.assertEqual(self.engine.read_bytes(), original_engine)

        receipt = self.switch("fa_fa_dub")
        self.assertEqual((receipt["text_lang"], receipt["audio_lang"]), ("fa", "fa_dub"))
        self.assertEqual(self.text.read_bytes(), b"persian text")
        self.assertEqual(self.dialogue.read_bytes(), b"persian dialogue")
        self.assertEqual(self.engine.read_bytes(), original_engine)

        self.switch("en_en")
        self.assertEqual(self.text.read_bytes(), original_text)
        self.assertEqual(self.dialogue.read_bytes(), original_dialogue)
        self.assertEqual(self.engine.read_bytes(), original_engine)
        uninstall(self.game)
        self.assertEqual(self.text.read_bytes(), original_text)
        self.assertEqual(self.dialogue.read_bytes(), original_dialogue)
        self.assertEqual(self.engine.read_bytes(), original_engine)

    def test_new_file_is_removed_when_returning_to_original_mode(self):
        new_target = self.game / "GAMELOGIC" / "new.sps"
        (self.package / "new.sps").write_bytes(b"new dialogue")
        value = json.loads(self.manifest.read_text(encoding="utf-8"))
        entry = {
            "source": "new.sps",
            "target": "GAMELOGIC/new.sps",
            "sha256": sha256_file(self.package / "new.sps"),
        }
        value["modes"][3]["files"].append(entry)
        self.manifest.write_text(json.dumps(value), encoding="utf-8")
        self.switch("fa_fa_dub")
        self.assertTrue(new_target.exists())
        self.switch("en_en")
        self.assertFalse(new_target.exists())
        # The receipt contains an absent new file with a null installed hash.
        uninstall(self.game)
        self.assertFalse(new_target.exists())

    def test_reinstall_reuses_verified_retained_backup(self):
        self.switch("fa_en")
        uninstall(self.game)
        self.switch("fa_en")
        self.assertEqual(self.text.read_bytes(), b"persian text")
        uninstall(self.game)
        self.assertEqual(self.text.read_bytes(), b"original text")

    def test_changed_target_is_not_overwritten_by_switch(self):
        self.switch("fa_en")
        self.text.write_bytes(b"user change")
        with self.assertRaises(InstallError):
            self.switch("en_en")
        self.assertEqual(self.text.read_bytes(), b"user change")

    def test_receipt_failure_rolls_back_files_and_new_backups(self):
        with patch("modcore.language_modes._write_json_atomic", side_effect=OSError("receipt failed")):
            with self.assertRaises(InstallError):
                self.switch("fa_en")
        self.assertEqual(self.text.read_bytes(), b"original text")
        self.assertEqual(self.dialogue.read_bytes(), b"original dialogue")
        self.assertFalse((self.game / "NFSMods_Persian" / "install_manifest.json").exists())

    def test_manifest_must_include_all_four_states(self):
        value = json.loads(self.manifest.read_text(encoding="utf-8"))
        value["modes"].pop()
        self.manifest.write_text(json.dumps(value), encoding="utf-8")
        with self.assertRaises(InstallError):
            switch_mode(self.manifest, self.game, "fa_en")


if __name__ == "__main__":
    unittest.main()
