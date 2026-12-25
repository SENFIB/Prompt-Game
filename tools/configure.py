#!/usr/bin/env python3
"""Launch the standalone Persian/dual-language configuration window."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ui.config_app import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
