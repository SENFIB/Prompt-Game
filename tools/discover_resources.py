#!/usr/bin/env python3
"""Read-only inventory of likely text/audio/resource files in an HPR install.

This command lists metadata only.  It does not decode BNDL/BUNDLE/SB/audio
formats, extract copyrighted assets, or modify the game.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from modcore.game import GameDetectionError, detect_game  # noqa: E402

TEXT_SUFFIXES = {".txt", ".json", ".xml", ".csv", ".loc", ".strings", ".ini", ".cfg"}
AUDIO_SUFFIXES = {".wav", ".ogg", ".mp3", ".flac", ".eax", ".ea", ".opus"}
RESOURCE_SUFFIXES = {".bndl", ".bundle", ".sb", ".bin", ".ebx", ".dat"}


def category(relative: Path) -> str:
    suffix = relative.suffix.lower()
    parts = {part.lower() for part in relative.parts}
    if suffix in TEXT_SUFFIXES or "loc" in parts or "language" in parts:
        return "text_candidate"
    if suffix in AUDIO_SUFFIXES or "audio" in parts or "sound" in parts or "voice" in parts:
        return "audio_candidate"
    if suffix in RESOURCE_SUFFIXES or parts & {"gamelogic", "characters", "vehicles", "ui"}:
        return "resource_candidate"
    return "other"


def discover(root: Path) -> dict:
    installation = detect_game(root)
    files: list[dict] = []
    for directory, dirnames, filenames in os.walk(installation.root, followlinks=False):
        current = Path(directory)
        # Do not traverse mod backups or VCS metadata.
        dirnames[:] = [
            name
            for name in dirnames
            if name not in {".git", "NFSMods_Persian", "__pycache__"}
            and not (current / name).is_symlink()
        ]
        for filename in filenames:
            path = current / filename
            if path.is_symlink() or not path.is_file():
                continue
            try:
                relative = path.relative_to(installation.root)
                stat = path.stat()
            except OSError:
                continue
            files.append(
                {
                    "path": relative.as_posix(),
                    "size": stat.st_size,
                    "category": category(relative),
                }
            )
    files.sort(key=lambda item: item["path"].casefold())
    counts: dict[str, int] = {}
    for item in files:
        counts[item["category"]] = counts.get(item["category"], 0) + 1
    return {
        "schema_version": 1,
        "game": installation.as_dict(),
        "file_count": len(files),
        "category_counts": counts,
        "files": files,
        "warning": "Metadata inventory only; resource formats have not been decoded.",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, help="Write the JSON inventory here")
    args = parser.parse_args(argv)
    try:
        report = discover(args.game_root)
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(
                json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
        # Avoid dumping a multi-gigabyte file list to the terminal; the output
        # file is the complete artifact.
        summary = {key: value for key, value in report.items() if key != "files"}
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    except (GameDetectionError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
