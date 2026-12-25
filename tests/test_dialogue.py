from __future__ import annotations

import unittest

from modcore.dialogue import inventory_report, validate_inventory


class DialogueTests(unittest.TestCase):
    def test_empty_inventory_is_not_complete(self):
        report = inventory_report([])
        self.assertFalse(report["complete"])
        self.assertEqual(report["errors"], [])

    def test_ready_line_requires_all_metadata(self):
        row = {
            "line_id": "line-001",
            "category": "police_comms",
            "speaker": "Dispatcher",
            "source_text": "Stop.",
            "persian_text": "توقف کنید.",
            "source_asset": "audio/line-001.wav",
            "source_sha256": "a" * 64,
            "source_duration_seconds": "1.0",
            "target_asset": "audio/fa/line-001.wav",
            "target_sha256": "b" * 64,
            "status": "ready",
            "license": "documented-permission",
            "notes": "",
        }
        self.assertEqual(validate_inventory([row]), [])
        self.assertTrue(inventory_report([row])["complete"])
        row["target_sha256"] = ""
        self.assertTrue(validate_inventory([row]))
        row["target_sha256"] = "b" * 64
        row["source_sha256"] = "not-a-hash"
        row["source_duration_seconds"] = "-1"
        errors = validate_inventory([row])
        self.assertTrue(any("source_sha256" in error for error in errors))
        self.assertTrue(any("source_duration_seconds" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
