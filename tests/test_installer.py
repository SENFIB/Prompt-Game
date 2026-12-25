from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from modcore.game import sha256_file
from modcore.installer import InstallError, install, plan_install, uninstall
from tests.test_game import make_fake_exe


class InstallerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name)
        self.game = self.base / "game"
        self.game.mkdir()
        make_fake_exe(self.game / "NFS11Remastered.exe")
        (self.game / "GAMELOGIC").mkdir()
        self.package = self.base / "package"
        self.package.mkdir()
        (self.package / "new.bin").write_bytes(b"new")
        (self.game / "GAMELOGIC" / "test.bin").write_bytes(b"original")
        self.manifest = self.package / "manifest.json"
        self.write_manifest(
            [
                {
                    "source": "new.bin",
                    "target": "GAMELOGIC/test.bin",
                    "sha256": sha256_file(self.package / "new.bin"),
                    "target_sha256": sha256_file(self.game / "GAMELOGIC" / "test.bin"),
                }
            ],
            with_game=True,
        )

    def tearDown(self):
        self.temp.cleanup()

    def write_manifest(self, files, with_game=True):
        value = {"schema_version": 1, "files": files}
        if with_game:
            value["game"] = {
                "executable": "NFS11Remastered.exe",
                "sha256": sha256_file(self.game / "NFS11Remastered.exe"),
            }
        self.manifest.write_text(json.dumps(value), encoding="utf-8")

    def test_install_and_uninstall_restores_original_bytes(self):
        original = (self.game / "GAMELOGIC" / "test.bin").read_bytes()
        plan = plan_install(self.manifest, self.game)
        receipt = install(plan)
        self.assertEqual((self.game / "GAMELOGIC" / "test.bin").read_bytes(), b"new")
        self.assertTrue(receipt["files"][0]["originally_existed"])
        report = uninstall(self.game)
        self.assertEqual((self.game / "GAMELOGIC" / "test.bin").read_bytes(), original)
        self.assertEqual(report["status"], "uninstalled")
        self.assertFalse((self.game / "NFSMods_Persian" / "install_manifest.json").exists())
        self.assertTrue((self.game / "NFSMods_Persian" / "backup").exists())

    def test_new_file_is_removed_on_uninstall(self):
        self.write_manifest(
            [{"source": "new.bin", "target": "GAMELOGIC/new.bin"}], with_game=True
        )
        install(plan_install(self.manifest, self.game))
        self.assertTrue((self.game / "GAMELOGIC" / "new.bin").exists())
        uninstall(self.game)
        self.assertFalse((self.game / "GAMELOGIC" / "new.bin").exists())

    def test_missing_new_file_is_allowed_during_uninstall(self):
        self.write_manifest(
            [{"source": "new.bin", "target": "GAMELOGIC/new.bin"}], with_game=True
        )
        install(plan_install(self.manifest, self.game))
        new_target = self.game / "GAMELOGIC" / "new.bin"
        new_target.unlink()
        uninstall(self.game)
        self.assertFalse(new_target.exists())

    def test_missing_original_file_is_refused_during_uninstall(self):
        install(plan_install(self.manifest, self.game))
        original_target = self.game / "GAMELOGIC" / "test.bin"
        original_target.unlink()
        with self.assertRaises(InstallError):
            uninstall(self.game)
        self.assertTrue((self.game / "NFSMods_Persian" / "install_manifest.json").exists())

    def test_reinstall_reuses_verified_retained_backup(self):
        install(plan_install(self.manifest, self.game))
        uninstall(self.game)
        backup = next((self.game / "NFSMods_Persian" / "backup").rglob("test.bin"))
        original_backup = backup.read_bytes()
        install(plan_install(self.manifest, self.game))
        self.assertEqual((self.game / "GAMELOGIC" / "test.bin").read_bytes(), b"new")
        self.assertEqual(backup.read_bytes(), original_backup)
        uninstall(self.game)
        self.assertEqual((self.game / "GAMELOGIC" / "test.bin").read_bytes(), b"original")

    def test_tampered_retained_backup_is_refused_on_reinstall(self):
        install(plan_install(self.manifest, self.game))
        uninstall(self.game)
        backup = next((self.game / "NFSMods_Persian" / "backup").rglob("test.bin"))
        backup.write_bytes(b"tampered")
        with self.assertRaises(InstallError):
            plan_install(self.manifest, self.game)
        self.assertEqual((self.game / "GAMELOGIC" / "test.bin").read_bytes(), b"original")

    def test_unverified_game_target_is_refused(self):
        self.write_manifest(
            [{"source": "new.bin", "target": "GAMELOGIC/test.bin"}], with_game=False
        )
        with self.assertRaises(InstallError):
            plan_install(self.manifest, self.game)

    def test_wrong_fingerprint_is_refused(self):
        value = json.loads(self.manifest.read_text(encoding="utf-8"))
        value["game"]["sha256"] = "0" * 64
        self.manifest.write_text(json.dumps(value), encoding="utf-8")
        with self.assertRaises(Exception):
            plan_install(self.manifest, self.game)
        value["game"]["sha256"] = "not-a-sha256"
        self.manifest.write_text(json.dumps(value), encoding="utf-8")
        with self.assertRaisesRegex(InstallError, "64-character"):
            plan_install(self.manifest, self.game)

    def test_path_traversal_is_refused(self):
        self.write_manifest(
            [{"source": "new.bin", "target": "../outside.bin"}], with_game=True
        )
        with self.assertRaises(InstallError):
            plan_install(self.manifest, self.game)

    def test_changed_target_is_not_overwritten_by_uninstall(self):
        install(plan_install(self.manifest, self.game))
        (self.game / "GAMELOGIC" / "test.bin").write_bytes(b"user change")
        with self.assertRaises(InstallError):
            uninstall(self.game)
        self.assertEqual((self.game / "GAMELOGIC" / "test.bin").read_bytes(), b"user change")

    def test_mod_only_manifest_can_stage_without_game_fingerprint(self):
        self.write_manifest(
            [{"source": "new.bin", "target": "NFSMods_Persian/font/new.bin"}],
            with_game=False,
        )
        install(plan_install(self.manifest, self.game))
        self.assertEqual((self.game / "NFSMods_Persian" / "font" / "new.bin").read_bytes(), b"new")
        uninstall(self.game)
        self.assertFalse((self.game / "NFSMods_Persian" / "font" / "new.bin").exists())

    def test_receipt_failure_rolls_back_replaced_file(self):
        original = (self.game / "GAMELOGIC" / "test.bin").read_bytes()
        plan = plan_install(self.manifest, self.game)
        with patch("modcore.installer._write_json_atomic", side_effect=OSError("receipt failed")):
            with self.assertRaises(InstallError):
                install(plan)
        self.assertEqual((self.game / "GAMELOGIC" / "test.bin").read_bytes(), original)
        self.assertFalse((self.game / "NFSMods_Persian" / "install_manifest.json").exists())

    def test_symlink_source_is_refused(self):
        (self.package / "link.bin").symlink_to(self.package / "new.bin")
        self.write_manifest(
            [{"source": "link.bin", "target": "GAMELOGIC/test.bin"}], with_game=True
        )
        with self.assertRaises(InstallError):
            plan_install(self.manifest, self.game)

    def test_tampered_backup_is_refused_before_restore(self):
        install(plan_install(self.manifest, self.game))
        backup = next((self.game / "NFSMods_Persian" / "backup").rglob("test.bin"))
        backup.write_bytes(b"tampered")
        with self.assertRaises(InstallError):
            uninstall(self.game)
        self.assertEqual((self.game / "GAMELOGIC" / "test.bin").read_bytes(), b"new")


if __name__ == "__main__":
    unittest.main()
