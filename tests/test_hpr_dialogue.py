from __future__ import annotations

import unittest

from modcore.catalog import validate_translation
from modcore.hpr_dialogue import (
    DialogueDraftError,
    adapt_dialogue_draft,
    parse_wording_line_id,
)


class HprDialogueDraftTests(unittest.TestCase):
    def test_adapts_bare_mapping_and_passes_catalog_validation(self):
        source, translation = adapt_dialogue_draft(
            {732584: "Suspect immobilised.", 999: "Bye"},
            {"wording_732584": "مظنون از کار افتاد."},
            source_resource="LANGUAGE/0001.BNDL",
        )
        self.assertEqual(source["entries"], [{
            "id": "wording_732584",
            "category": "subtitles",
            "source": "Suspect immobilised.",
        }])
        self.assertEqual(translation["translations"], {"wording_732584": "مظنون از کار افتاد."})
        self.assertTrue(validate_translation(source, translation)["complete"])

    def test_accepts_builder_style_wrapper_without_changing_text(self):
        source, translation = adapt_dialogue_draft(
            {123: "Hello"},
            {"translations": {"wording_123": "سلام"}},
        )
        self.assertEqual(source["entries"][0]["source"], "Hello")
        self.assertEqual(translation["translations"]["wording_123"], "سلام")

    def test_rejects_missing_or_empty_english_source(self):
        with self.assertRaises(DialogueDraftError):
            adapt_dialogue_draft({}, {"wording_123": "سلام"})
        with self.assertRaises(DialogueDraftError):
            adapt_dialogue_draft({123: ""}, {"wording_123": "سلام"})

    def test_rejects_malformed_and_duplicate_ids(self):
        with self.assertRaises(DialogueDraftError):
            parse_wording_line_id("line_123")
        with self.assertRaises(DialogueDraftError):
            adapt_dialogue_draft(
                {123: "Hello"},
                {"wording_123": "سلام", "wording_0123": "درود"},
            )


if __name__ == "__main__":
    unittest.main()
