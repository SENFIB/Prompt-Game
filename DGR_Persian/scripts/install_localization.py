#!/usr/bin/env python3
"""Copy the Persian Everything.locres into the game folder (with backups).

This is a loose-file replacement: it never touches the PAK files.  Each target
``Everything.locres`` is backed up once (``*.orig``) before it is overwritten,
and ``--restore`` puts the originals back.

Usage (Windows example):
    python install_localization.py --game-dir "C:\\Games\\Days Gone" --locres Everything.fa.locres --locale en
    python install_localization.py --game-dir "C:\\Games\\Days Gone" --restore --locale en

NOTE: Days Gone reads localisation from the PAK.  Loose-file replacement only
takes effect if the game's loader picks up the loose file; verify in-game.
"""
from __future__ import annotations

import argparse
import hashlib
import shutil
import sys
from pathlib import Path

LOC_REL = Path("BendGame/Content/Localization/Everything")


def target_path(game_dir: Path, locale: str) -> Path:
    return game_dir / LOC_REL / locale / "Everything.locres"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def install(game_dir: Path, locres: Path, locale: str) -> int:
    target = target_path(game_dir, locale)
    if not target.exists():
        print(f"ERROR: target not found: {target}", file=sys.stderr)
        return 2
    backup = target.with_suffix(".locres.orig")
    if not backup.exists():
        shutil.copy2(target, backup)
        print(f"backup -> {backup}")
    shutil.copy2(locres, target)
    print(f"installed {locres.name} -> {target} (sha256 {sha256(target)[:12]}...)")
    return 0


def restore(game_dir: Path, locale: str) -> int:
    target = target_path(game_dir, locale)
    backup = target.with_suffix(".locres.orig")
    if not backup.exists():
        print(f"ERROR: no backup at {backup}", file=sys.stderr)
        return 2
    shutil.copy2(backup, target)
    print(f"restored {target} from {backup}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--game-dir", type=Path, required=True)
    parser.add_argument("--locale", default="en", help="game locale folder to replace (default: en)")
    parser.add_argument("--locres", type=Path, help="Everything.fa.locres to install")
    parser.add_argument("--restore", action="store_true", help="restore the original file")
    args = parser.parse_args()
    if args.restore:
        return restore(args.game_dir, args.locale)
    if not args.locres:
        parser.error("--locres is required unless --restore is given")
    return install(args.game_dir, args.locres, args.locale)


if __name__ == "__main__":
    raise SystemExit(main())
