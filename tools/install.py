#!/usr/bin/env python3
"""Dry-run or apply a verified, reversible file installation manifest."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from modcore.installer import InstallError, install, plan_install  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game-root", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Write files and backups (without --apply this is a dry run)",
    )
    args = parser.parse_args(argv)
    try:
        plan = plan_install(args.manifest, args.game_root)
        if not args.apply:
            print(
                json.dumps(
                    {
                        "status": "dry_run",
                        "game": plan.installation.as_dict(),
                        "files": [op.relative_target.as_posix() for op in plan.operations],
                    },
                    ensure_ascii=False,
                    indent=2,
                )
            )
            return 0
        receipt = install(plan)
    except (InstallError, OSError, RuntimeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(receipt, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
