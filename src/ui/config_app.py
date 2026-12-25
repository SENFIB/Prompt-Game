"""Small Tkinter configuration window for independent language selection."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from modcore.constants import (
    AUDIO_LANG_ENGLISH,
    AUDIO_LANG_PERSIAN_DUB,
    LANG_DISPLAY,
    TEXT_LANG_ENGLISH,
    TEXT_LANG_PERSIAN,
)
from modcore.settings import SettingsStore, default_settings_path
from .controller import ConfigController


class ConfigWindow:
    """Tkinter view; import this module only on a machine with a display."""

    def __init__(self, root, controller: ConfigController):
        import tkinter as tk
        from tkinter import ttk

        self.root = root
        self.controller = controller
        self.root.title("NFS HPR — Persian / Dual language")
        self.root.minsize(680, 360)
        current = controller.current
        self.text_choices = {
            LANG_DISPLAY[TEXT_LANG_PERSIAN]: TEXT_LANG_PERSIAN,
            LANG_DISPLAY[TEXT_LANG_ENGLISH]: TEXT_LANG_ENGLISH,
        }
        self.audio_choices = {
            LANG_DISPLAY[AUDIO_LANG_PERSIAN_DUB]: AUDIO_LANG_PERSIAN_DUB,
            LANG_DISPLAY[AUDIO_LANG_ENGLISH]: AUDIO_LANG_ENGLISH,
        }
        self.text_var = tk.StringVar(
            value=next(label for label, code in self.text_choices.items() if code == current.text_lang)
        )
        self.audio_var = tk.StringVar(
            value=next(label for label, code in self.audio_choices.items() if code == current.audio_lang)
        )
        self.status_var = tk.StringVar(value="Text and audio are independent.")

        frame = ttk.Frame(root, padding=20)
        frame.grid(row=0, column=0, sticky="nsew")
        root.columnconfigure(0, weight=1)
        root.rowconfigure(0, weight=1)
        frame.columnconfigure(1, weight=1)

        ttk.Label(frame, text="تنظیمات بومی‌سازی فارسی / Persian localization").grid(
            row=0, column=0, columnspan=2, pady=(0, 18), sticky="w"
        )
        ttk.Label(frame, text="Text language / زبان متن:").grid(
            row=1, column=0, padx=(0, 12), pady=8, sticky="w"
        )
        ttk.Combobox(
            frame,
            textvariable=self.text_var,
            values=tuple(self.text_choices),
            state="readonly",
            width=24,
        ).grid(row=1, column=1, pady=8, sticky="ew")
        ttk.Label(frame, text="Audio language / زبان صدا:").grid(
            row=2, column=0, padx=(0, 12), pady=8, sticky="w"
        )
        ttk.Combobox(
            frame,
            textvariable=self.audio_var,
            values=tuple(self.audio_choices),
            state="readonly",
            width=24,
        ).grid(row=2, column=1, pady=8, sticky="ew")
        ttk.Label(
            frame,
            text="Changing one selector never changes the other.\n"
            "زبان متن و صدا به‌صورت مستقل ذخیره می‌شوند.",
            justify="left",
        ).grid(row=3, column=0, columnspan=2, pady=(12, 18), sticky="w")
        ttk.Button(frame, text="Save settings / ذخیره تنظیمات", command=self.save).grid(
            row=4, column=0, columnspan=2, pady=6
        )
        ttk.Label(frame, textvariable=self.status_var, wraplength=460).grid(
            row=5, column=0, columnspan=2, pady=(12, 0), sticky="w"
        )

    def save(self) -> None:
        try:
            saved = self.controller.apply(
                self.text_choices[self.text_var.get()],
                self.audio_choices[self.audio_var.get()],
            )
        except Exception as exc:  # Tkinter must show validation errors to the user
            self.status_var.set(f"Error: {exc}")
            return
        self.status_var.set(
            f"Saved — text: {saved.text_lang}, audio: {saved.audio_lang}. "
            "تنظیمات ذخیره شد."
        )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--settings", type=Path, help="Explicit settings JSON path")
    parser.add_argument("--game-root", type=Path, help="Use settings beside this game root")
    args = parser.parse_args(argv)
    path = args.settings or default_settings_path(args.game_root)
    try:
        import tkinter as tk
    except ImportError:
        print("Tkinter is required for the graphical interface; use tools/settings_cli.py", file=sys.stderr)
        return 2
    root = tk.Tk()
    ConfigWindow(root, ConfigController(SettingsStore(path)))
    root.mainloop()
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
