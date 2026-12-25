#!/usr/bin/env python3
"""Dry-run or apply one of four reversible text/dialogue-audio states.

The manifest must list every replaceable file explicitly.  It never scans or
replaces music, engine, or environmental audio.  Without --apply this command
only prints the planned file actions.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from modcore.language_modes import MODE_IDS, switch_mode  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game-root", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--mode", choices=MODE_IDS, required=True)
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Apply the mode and update backups/receipt (default: dry run)",
    )
    args = parser.parse_args(argv)
    try:
        result = switch_mode(args.manifest, args.game_root, args.mode, apply=args.apply)
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
