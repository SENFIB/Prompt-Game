#!/usr/bin/env python3
"""Report an HPR executable fingerprint without modifying the installation."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from modcore.game import (  # noqa: E402
    GameDetectionError,
    detect_game,
    discover_game_roots,
    write_detection_report,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game-root", type=Path)
    parser.add_argument("--output", type=Path, help="Write the JSON report to this path")
    args = parser.parse_args(argv)
    try:
        if args.game_root is not None:
            roots = [args.game_root]
        else:
            roots = discover_game_roots()
            if not roots:
                raise GameDetectionError(
                    "No HPR root found automatically; pass --game-root with the folder "
                    "containing NFS11Remastered.exe"
                )
        reports = [detect_game(root) for root in roots]
        if args.output is not None:
            if len(reports) != 1:
                raise GameDetectionError("--output requires exactly one detected root")
            write_detection_report(reports[0], args.output)
        print(json.dumps([report.as_dict() for report in reports], ensure_ascii=False, indent=2))
    except (GameDetectionError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
