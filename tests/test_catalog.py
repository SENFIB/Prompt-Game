from __future__ import annotations

import copy
import unittest
from pathlib import Path

from modcore.catalog import (
    CatalogError,
    make_visual_catalog,
    read_json,
    validate_translation,
)

ROOT = Path(__file__).resolve().parents[1]


class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.source = read_json(ROOT / "data/strings/mod_ui_en.json")
        self.translation = read_json(ROOT / "data/strings/mod_ui_fa.json")

    def test_bundled_standalone_ui_catalog_is_complete(self):
        report = validate_translation(self.source, self.translation)
        self.assertTrue(report["complete"])
        self.assertEqual(report["source_entries"], report["translated_entries"])

    def test_missing_and_placeholder_mismatch_are_rejected(self):
        missing = copy.deepcopy(self.translation)
        missing["translations"].pop("mod_ui.save")
        with self.assertRaises(CatalogError):
            validate_translation(self.source, missing)
        # Add a placeholder to the source in a separate minimal catalog so the
        # test checks preservation rather than an unrelated mismatch.
        source = {
            "schema_version": 1,
            "source_language": "en",
            "entries": [{"id": "x", "category": "settings", "source": "Save {name}"}],
        }
        translation = {
            "schema_version": 1,
            "target_language": "fa",
            "translations": {"x": "ذخیره {wrong}"},
        }
        with self.assertRaises(CatalogError):
            validate_translation(source, translation)

    def test_empty_game_template_is_not_complete(self):
        source = read_json(ROOT / "data/strings/en_source.json")
        translation = read_json(ROOT / "data/strings/fa_translation.json")
        report = validate_translation(source, translation, require_complete=False)
        self.assertFalse(report["complete"])
        with self.assertRaises(CatalogError):
            validate_translation(source, translation)

    def test_visual_output_does_not_overwrite_logical_text(self):
        visual = make_visual_catalog(self.source, self.translation)
        self.assertNotEqual(visual["mod_ui.text_language"], self.translation["translations"]["mod_ui.text_language"])
        self.assertEqual(self.translation["translations"]["mod_ui.text_language"], "زبان متن")


if __name__ == "__main__":
    unittest.main()
