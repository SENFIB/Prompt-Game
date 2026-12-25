#!/usr/bin/env python3
"""Read or independently change persisted text/audio language settings."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from modcore.settings import SettingsStore, default_settings_path  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--settings", type=Path, default=default_settings_path())
    parser.add_argument("--text-lang", choices=("fa", "en"))
    parser.add_argument("--audio-lang", choices=("fa_dub", "en"))
    args = parser.parse_args(argv)
    store = SettingsStore(args.settings)
    try:
        if args.text_lang is not None or args.audio_lang is not None:
            # Explicitly supplied values are the only values written.  An
            # omitted axis is loaded unchanged by SettingsStore.update.
            saved = store.update(text_lang=args.text_lang, audio_lang=args.audio_lang)
        else:
            saved = store.load()
    except (ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(saved.as_dict(), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
