#!/usr/bin/env python3
"""Inventory HPR Speech audio IDs and optional local SPS metadata.

The speech inventory must come from ``extract_hpr_speech.py``.  This command
only reads it and local files; it does not decode, encode, install, or modify
any game asset.  JSON/CSV outputs may contain proprietary resource IDs and should
be kept outside Git.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from modcore.hpr_assets import (  # noqa: E402
    AssetInventoryError,
    build_asset_inventory,
    write_asset_csv,
    write_asset_json,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", type=Path, required=True, help="JSON from extract_hpr_speech.py")
    parser.add_argument("--sps-root", type=Path, help="Optional directory containing extracted numeric SPS files")
    parser.add_argument("--output", type=Path, required=True, help="Local JSON inventory (keep outside Git)")
    parser.add_argument("--csv-output", type=Path, help="Optional CSV summary of the same inventory")
    args = parser.parse_args(argv)
    try:
        source = json.loads(args.inventory.read_text(encoding="utf-8"))
        if not isinstance(source, dict):
            raise AssetInventoryError("speech inventory JSON must contain an object")
        result = build_asset_inventory(source, args.sps_root)
        result["source_inventory"] = str(args.inventory)
        result["sps_root"] = str(args.sps_root) if args.sps_root is not None else None
        write_asset_json(args.output, result)
        if args.csv_output:
            write_asset_csv(args.csv_output, result)
        print(
            json.dumps(
                {
                    "output": str(args.output),
                    "csv_output": str(args.csv_output) if args.csv_output else None,
                    "counts": result["counts"],
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0
    except (OSError, UnicodeError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
