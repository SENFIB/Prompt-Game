#!/usr/bin/env python3
"""Adapt a recovered bare HPR dialogue mapping for the text-package builder.

The input language DAT must be an already extracted HPR language resource.  The
output catalogs can contain proprietary game text; write them outside Git and
do not redistribute them as mod assets.  This tool never modifies game files.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from modcore.catalog import CatalogError, validate_source, write_json  # noqa: E402
from modcore.hpr_dialogue import DialogueDraftError, adapt_dialogue_draft  # noqa: E402
from modcore.hpr_genesys import HprGenesysError, read_language_file  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--language-file", type=Path, required=True, help="Extracted HPR English language DAT")
    parser.add_argument("--draft", type=Path, required=True, help="Recovered bare wording-ID-to-Persian JSON mapping")
    parser.add_argument("--source-output", type=Path, required=True, help="Output source catalog JSON")
    parser.add_argument("--translation-output", type=Path, required=True, help="Output Persian translation catalog JSON")
    parser.add_argument("--category", default="subtitles", help="Source entry category (default: subtitles)")
    parser.add_argument("--scope", default="hpr_dialogue_research", help="Catalog scope label")
    parser.add_argument("--source-resource", default="", help="Optional source resource label")
    args = parser.parse_args(argv)
    try:
        with args.draft.open("r", encoding="utf-8") as handle:
            draft = json.load(handle)
        language = read_language_file(args.language_file)
        source, translation = adapt_dialogue_draft(
            language,
            draft,
            category=args.category,
            scope=args.scope,
            source_resource=args.source_resource,
        )
        validate_source(source)
        write_json(args.source_output, source)
        write_json(args.translation_output, translation)
    except (OSError, UnicodeError, ValueError, CatalogError, DialogueDraftError, HprGenesysError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps({
        "source_entries": len(source["entries"]),
        "translations": len(translation["translations"]),
        "source_output": str(args.source_output),
        "translation_output": str(args.translation_output),
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
