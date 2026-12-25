#!/usr/bin/env python3
"""Extract read-only HPR ScriptLine/Speech research metadata.

The input must be an already unpacked HPR GAMELOGIC directory.  An optional
HPR language DAT adds the corresponding source text.  The output can contain
copyrighted game text and IDs; write it outside Git and do not redistribute it
as part of the mod.  This command never modifies game files or creates audio.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from modcore.hpr_genesys import (  # noqa: E402
    HprGenesysError,
    add_source_text,
    extract_speech_records,
    read_language_file,
    write_inventory,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gamelogic-root", type=Path, required=True, help="Unpacked HPR GAMELOGIC directory")
    parser.add_argument("--language-file", type=Path, help="Optional unpacked HPR language DAT for source text")
    parser.add_argument("--output", type=Path, required=True, help="Local JSON research artifact (keep outside Git)")
    args = parser.parse_args(argv)
    try:
        inventory = extract_speech_records(args.gamelogic_root)
        if args.language_file:
            inventory = add_source_text(inventory, read_language_file(args.language_file))
        write_inventory(args.output, inventory)
        print(json.dumps({"output": str(args.output), "counts": inventory["counts"]}, ensure_ascii=False, indent=2))
        return 0
    except (HprGenesysError, OSError, UnicodeError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
