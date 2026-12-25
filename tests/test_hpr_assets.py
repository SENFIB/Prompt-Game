from __future__ import annotations

import csv
import hashlib
import tempfile
import unittest
from pathlib import Path

from modcore.hpr_assets import (
    AssetInventoryError,
    build_asset_inventory,
    write_asset_csv,
)
from modcore.hpr_sps import SpsFormatError, read_sps_header


def sps_fixture(num_samples: int = 278400, sample_rate: int = 48000) -> bytes:
    header1 = (1 << 28) | (5 << 24) | sample_rate
    header2 = (1 << 30) | num_samples
    header = (
        ((0x48 << 24) | 12).to_bytes(4, "big")
        + header1.to_bytes(4, "big")
        + header2.to_bytes(4, "big")
    )
    return header + b"D\x00\x00\x04" + b"\0" * 4


class HprSpsTests(unittest.TestCase):
    def test_reads_bounded_sps_v1_header(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "101.SPS"
            path.write_bytes(sps_fixture())
            header = read_sps_header(path)
        self.assertEqual(header.version, 1)
        self.assertEqual(header.codec_id, 5)
        self.assertEqual(header.codec, "EALayer3 v1")
        self.assertEqual(header.channels, 1)
        self.assertEqual(header.sample_rate, 48000)
        self.assertEqual(header.num_samples, 278400)
        self.assertAlmostEqual(header.duration_seconds, 5.8)
        self.assertEqual(header.data_offset, 12)

    def test_rejects_truncated_or_wrong_header(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "bad.SPS"
            path.write_bytes(b"not an SPS")
            with self.assertRaises(SpsFormatError):
                read_sps_header(path)
            path.write_bytes(b"\x00" + sps_fixture()[1:])
            with self.assertRaises(SpsFormatError):
                read_sps_header(path)


class HprAssetInventoryTests(unittest.TestCase):
    def inventory(self):
        return {
            "records": [
                {
                    "source": "GAMEPLAY/GenesysInstance/test.dat",
                    "object_offset": "0x70",
                    "script_line_id": 7,
                    "wording_id": 10,
                    "audio": {"en_US": [101, 0], "de": [202, 202], "es": []},
                }
            ]
        }

    def test_references_zeroes_hashes_and_unreferenced_files(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "101.SPS").write_bytes(sps_fixture())
            (root / "202.SPS").write_bytes(sps_fixture(48000))
            (root / "303.SPS").write_bytes(sps_fixture(96000))
            (root / "notes.SPS").write_bytes(b"not numeric")
            result = build_asset_inventory(self.inventory(), root)
            output = root / "inventory.csv"
            write_asset_csv(output, result)
            with output.open(encoding="utf-8", newline="") as handle:
                rows = list(csv.DictReader(handle))

        counts = result["counts"]
        self.assertEqual(counts["unique_audio_ids"], 2)
        self.assertEqual(counts["nonzero_audio_references"], 3)
        self.assertEqual(counts["zero_audio_references"], 1)
        self.assertEqual(counts["local_sps_files"], 3)
        self.assertEqual(counts["referenced_ids_with_local_file"], 2)
        self.assertEqual(counts["unreferenced_local_files"], 1)
        self.assertEqual(counts["non_numeric_sps_files"], 1)
        first = result["assets"][0]
        self.assertEqual(first["id"], 101)
        self.assertEqual(first["local_status"], "available")
        self.assertEqual(first["local_files"][0]["sha256"], hashlib.sha256(sps_fixture()).hexdigest())
        self.assertEqual(result["assets"][1]["reference_count"], 2)
        self.assertEqual(len(result["zero_references"]), 1)
        self.assertEqual(len(rows), 2)

    def test_duplicate_ids_are_not_silently_selected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "101.SPS").write_bytes(sps_fixture())
            (root / "nested").mkdir()
            (root / "nested" / "101.SPS").write_bytes(sps_fixture())
            result = build_asset_inventory(self.inventory(), root)
        self.assertEqual(result["assets"][0]["local_status"], "ambiguous_local")
        self.assertEqual(result["counts"]["referenced_ids_with_ambiguous_local_files"], 1)

    def test_missing_root_is_an_error_and_unchecked_is_explicit(self):
        with self.assertRaises(AssetInventoryError):
            build_asset_inventory(self.inventory(), "/does/not/exist")
        result = build_asset_inventory(self.inventory())
        self.assertEqual(result["assets"][0]["local_status"], "not_checked")


if __name__ == "__main__":
    unittest.main()
