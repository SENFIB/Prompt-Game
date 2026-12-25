from __future__ import annotations

import struct
import tempfile
import unittest
from pathlib import Path

from modcore.game import GameDetectionError, detect_game, sha256_file


def make_fake_exe(path: Path, timestamp: int = 0x613F368C) -> None:
    dos = bytearray(64)
    dos[:2] = b"MZ"
    struct.pack_into("<I", dos, 0x3C, 64)
    pe = bytearray(24)
    pe[:4] = b"PE\0\0"
    struct.pack_into("<H", pe, 4, 0x8664)
    struct.pack_into("<I", pe, 8, timestamp)
    path.write_bytes(dos + pe)


class GameTests(unittest.TestCase):
    def test_detects_signature_and_fingerprint_without_modifying(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            exe = root / "NFS11Remastered.exe"
            make_fake_exe(exe)
            (root / "GAMELOGIC").mkdir()
            before = sha256_file(exe)
            report = detect_game(root)
            self.assertTrue(report.layout_verified)
            self.assertEqual(report.pe_timestamp, 0x613F368C)
            self.assertEqual(report.executable_sha256, before)
            self.assertEqual(sha256_file(exe), before)
            self.assertEqual(report.version, "unknown")

    def test_arbitrary_executable_is_not_a_verified_layout(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            make_fake_exe(root / "NFS11Remastered.exe")
            report = detect_game(root)
            self.assertFalse(report.layout_verified)

    def test_wrong_root_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaises(GameDetectionError):
                detect_game(temp)


if __name__ == "__main__":
    unittest.main()
