#!/usr/bin/env python3
"""Import a verified text extraction CSV into the source catalog format.

The CSV must already contain game-provided IDs and English source text.  This
tool does not extract or interpret proprietary game resources.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from modcore.catalog import CatalogError, validate_source, write_json  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True, help="Verified extraction CSV")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        entries = []
        with args.input.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            required = {"id", "category", "source"}
            if not required.issubset(reader.fieldnames or []):
                raise CatalogError("CSV must contain id, category, and source columns")
            for row in reader:
                entry = {
                    "id": (row.get("id") or "").strip(),
                    "category": (row.get("category") or "").strip(),
                    "source": row.get("source") or "",
                }
                if row.get("context"):
                    entry["context"] = row["context"]
                entries.append(entry)
        catalog = {
            "schema_version": 1,
            "scope": "game_text_extraction",
            "status": "extracted_pending_translation_review",
            "source_language": "en",
            "entries": entries,
        }
        validate_source(catalog)
        write_json(args.output, catalog)
    except (OSError, csv.Error, CatalogError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps({"entries": len(entries), "output": str(args.output)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
