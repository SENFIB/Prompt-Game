#!/usr/bin/env python3
"""Verify bundled Vazirmatn files, license, and required Unicode coverage."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from modcore.constants import FONT_DIR, FONT_FILES, FONT_LICENSE_FILE  # noqa: E402
from modcore.shaping import _LAM_ALEF, _FORMS  # noqa: E402


def required_codepoints() -> set[int]:
    # Check the Persian/UI repertoire, not every letter in the Unicode Arabic
    # blocks (Vazirmatn is not required to cover unrelated scripts).
    base = set(map(ord, "آأإؤئابپتثجچحخدذرزژسشصضطظعغفقکگلمنوهیءةى"))
    points = {
        0x200C,  # ZWNJ
        0x060C,  # Arabic comma
        0x061F,  # Arabic question mark
        0x0640,  # tatweel
    }
    points.update(base)
    points.update(range(0x06F0, 0x06FA))
    for cp in base:
        if cp in _FORMS:
            points.update(_FORMS[cp])
    for forms in _LAM_ALEF.values():
        points.update(forms)
    return points


def verify(font_dir: Path) -> dict:
    try:
        from fontTools.ttLib import TTFont
    except ImportError as exc:
        raise RuntimeError("fontTools is required; install requirements.txt") from exc
    report: dict = {"font_dir": str(font_dir), "fonts": [], "missing": {}, "license_ok": False}
    license_path = font_dir / FONT_LICENSE_FILE
    license_text = license_path.read_text(encoding="utf-8") if license_path.is_file() else ""
    report["license_ok"] = "SIL OPEN FONT LICENSE" in license_text.upper()
    required = required_codepoints()
    for filename in FONT_FILES:
        path = font_dir / filename
        if not path.is_file():
            report["missing"][filename] = ["file"]
            continue
        font = TTFont(path, lazy=True)
        cmap = font.getBestCmap() or {}
        missing = sorted(cp for cp in required if cp not in cmap)
        report["fonts"].append(
            {"file": filename, "glyphs": len(font.getGlyphOrder()), "required_codepoints": len(required), "missing": [f"U+{cp:04X}" for cp in missing]}
        )
        if missing:
            report["missing"][filename] = [f"U+{cp:04X}" for cp in missing]
        font.close()
    report["ok"] = report["license_ok"] and not report["missing"]
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--font-dir", type=Path, default=ROOT / FONT_DIR)
    args = parser.parse_args(argv)
    try:
        report = verify(args.font_dir)
    except (OSError, RuntimeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
