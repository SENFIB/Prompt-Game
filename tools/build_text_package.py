#!/usr/bin/env python3
"""Build a validated logical/visual Persian text package.

This tool packages text and the licensed font only.  It does not edit a game
installation or claim that a Frostbite/Chameleon resource was modified.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from modcore.catalog import (  # noqa: E402
    CatalogError,
    make_visual_catalog,
    read_json,
    validate_translation,
    write_json,
)
from modcore.constants import FONT_DIR, FONT_FILES, FONT_LICENSE_FILE  # noqa: E402
from modcore.shaping import available_backends  # noqa: E402


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def build_package(
    source_path: Path,
    translation_path: Path,
    output: Path,
    *,
    allow_incomplete: bool = False,
    include_font: bool = True,
    shape: bool = True,
) -> dict:
    source = read_json(source_path)
    translation = read_json(translation_path)
    report = validate_translation(
        source, translation, require_complete=not allow_incomplete
    )
    if not report["complete"] and not allow_incomplete:
        raise CatalogError("Refusing to package an incomplete catalog")

    output.mkdir(parents=True, exist_ok=True)
    logical = dict(translation.get("translations", {}))
    visual = make_visual_catalog(source, translation) if shape else {}
    write_json(output / "fa_logical.json", logical)
    if shape:
        write_json(output / "fa_visual.json", visual)
    write_json(output / "coverage.json", report)

    if include_font:
        font_output = output / "font" / "Vazirmatn"
        font_output.mkdir(parents=True, exist_ok=True)
        for filename in FONT_FILES:
            source_font = ROOT / FONT_DIR / filename
            if not source_font.is_file():
                raise CatalogError(f"Missing bundled font: {source_font}")
            shutil.copy2(source_font, font_output / filename)
        shutil.copy2(ROOT / FONT_DIR / FONT_LICENSE_FILE, font_output / FONT_LICENSE_FILE)

    manifest = {
        "schema_version": 1,
        "package_type": "persian_text_and_font",
        "scope": source.get("scope", "unknown"),
        "source_status": source.get("status", "unknown"),
        "source_sha256": sha256(source_path),
        "translation_sha256": sha256(translation_path),
        "entries": report["source_entries"],
        "translated_entries": report["translated_entries"],
        "complete": report["complete"],
        "game_assets_included": False,
        "game_binary_modified": False,
        "shaping_backends": available_backends(),
        "visual_output_included": shape,
    }
    write_json(output / "manifest.json", manifest)
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=ROOT / "data/strings/mod_ui_en.json")
    parser.add_argument("--translation", type=Path, default=ROOT / "data/strings/mod_ui_fa.json")
    parser.add_argument("--output", type=Path, default=ROOT / "build/text-package")
    parser.add_argument("--allow-incomplete", action="store_true")
    parser.add_argument("--no-font", action="store_true", help="Do not copy the licensed font")
    parser.add_argument("--no-shape", action="store_true", help="Write logical text only")
    args = parser.parse_args(argv)
    try:
        manifest = build_package(
            args.source,
            args.translation,
            args.output,
            allow_incomplete=args.allow_incomplete,
            include_font=not args.no_font,
            shape=not args.no_shape,
        )
    except (CatalogError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
