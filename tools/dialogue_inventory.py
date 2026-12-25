#!/usr/bin/env python3
"""Validate/report a dialogue inventory; never creates or substitutes audio."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from modcore.dialogue import (  # noqa: E402
    DialogueError,
    inventory_report,
    read_inventory,
    write_inventory,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, help="Existing CSV or JSON inventory")
    parser.add_argument("--output", type=Path, help="Normalized CSV output")
    parser.add_argument("--init", action="store_true", help="Create a header-only inventory template")
    args = parser.parse_args(argv)
    try:
        if args.init:
            if not args.output:
                parser.error("--init requires --output")
            write_inventory(args.output, [])
            print(f"Created empty inventory template: {args.output}")
            return 0
        if not args.input:
            parser.error("provide --input or --init")
        rows = read_inventory(args.input)
        report = inventory_report(rows)
        if args.output:
            write_inventory(args.output, rows)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0 if not report["errors"] else 2
    except (DialogueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
