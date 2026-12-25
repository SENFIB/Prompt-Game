#!/usr/bin/env python3
"""Restore files from the mod's install receipt (use --apply to write)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from modcore.constants import MOD_FOLDER_NAME  # noqa: E402
from modcore.installer import InstallError, uninstall  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game-root", type=Path, required=True)
    parser.add_argument("--apply", action="store_true", help="Restore files; default is dry run")
    args = parser.parse_args(argv)
    try:
        if not args.apply:
            receipt = Path(args.game_root) / MOD_FOLDER_NAME / "install_manifest.json"
            if not receipt.is_file():
                raise InstallError("No install receipt was found; nothing to uninstall")
            print(json.dumps({"status": "dry_run", "receipt": str(receipt)}, indent=2))
            return 0
        report = uninstall(args.game_root)
    except (InstallError, OSError, RuntimeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
