"""Persistent, independent TEXT and AUDIO language selections.

This module is the settings foundation for both the standalone configuration
UI and any future game runtime integration.  It does not claim to hook the
game; a runtime plugin must read these two values without deriving one from
the other.
"""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import dataclass, replace
from itertools import product
from pathlib import Path
from typing import Iterator, Mapping

from .constants import (
    DEFAULT_AUDIO_LANG,
    DEFAULT_TEXT_LANG,
    SETTINGS_SCHEMA_VERSION,
    VALID_AUDIO_LANGS,
    VALID_TEXT_LANGS,
)


class SettingsError(ValueError):
    """Raised for invalid or unreadable language settings."""


@dataclass(frozen=True)
class LanguageSettings:
    """The two independent language axes.

    ``text_lang`` is ``fa`` or ``en``; ``audio_lang`` is ``fa_dub`` or ``en``.
    Neither field is a property of the other.
    """

    text_lang: str = DEFAULT_TEXT_LANG
    audio_lang: str = DEFAULT_AUDIO_LANG

    def __post_init__(self) -> None:
        if self.text_lang not in VALID_TEXT_LANGS:
            raise SettingsError(
                f"Invalid text language {self.text_lang!r}; expected one of {VALID_TEXT_LANGS}"
            )
        if self.audio_lang not in VALID_AUDIO_LANGS:
            raise SettingsError(
                f"Invalid audio language {self.audio_lang!r}; expected one of {VALID_AUDIO_LANGS}"
            )

    def as_dict(self) -> dict[str, object]:
        return {
            "schema_version": SETTINGS_SCHEMA_VERSION,
            "text_lang": self.text_lang,
            "audio_lang": self.audio_lang,
        }

    @classmethod
    def from_mapping(cls, value: Mapping[str, object]) -> "LanguageSettings":
        if not isinstance(value, Mapping):
            raise SettingsError("Settings root must be a JSON object")
        version = value.get("schema_version", SETTINGS_SCHEMA_VERSION)
        if version != SETTINGS_SCHEMA_VERSION:
            raise SettingsError(f"Unsupported settings schema version: {version!r}")

        # Accept the verbose aliases when reading hand-written config files,
        # but always write the canonical short keys.
        text = value.get("text_lang", value.get("text_language", DEFAULT_TEXT_LANG))
        audio = value.get("audio_lang", value.get("audio_language", DEFAULT_AUDIO_LANG))
        if not isinstance(text, str) or not isinstance(audio, str):
            raise SettingsError("text_lang and audio_lang must be strings")
        return cls(text_lang=text, audio_lang=audio)


def all_language_combinations() -> Iterator[LanguageSettings]:
    """Yield all four combinations without coupling the two axes."""
    for text, audio in product(VALID_TEXT_LANGS, VALID_AUDIO_LANGS):
        yield LanguageSettings(text_lang=text, audio_lang=audio)


def default_settings_path(game_root: str | os.PathLike[str] | None = None) -> Path:
    """Return a per-game or per-user settings path.

    A game root keeps the selection beside the mod-owned folder, which makes
    it portable with that installation.  With no game root, a per-user path is
    used for the standalone configuration tool.
    """
    if game_root is not None:
        return Path(game_root) / "NFSMods_Persian" / "persian_mod_settings.json"
    if os.name == "nt":
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
        return base / "NFSMods_Persian" / "persian_mod_settings.json"
    base = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return base / "nfshpr_fa_mod" / "persian_mod_settings.json"


class SettingsStore:
    """Atomic JSON-backed storage for :class:`LanguageSettings`."""

    def __init__(self, path: str | os.PathLike[str]):
        self.path = Path(path)

    def load(self) -> LanguageSettings:
        if not self.path.exists():
            return LanguageSettings()
        try:
            with self.path.open("r", encoding="utf-8") as handle:
                value = json.load(handle)
        except (OSError, json.JSONDecodeError) as exc:
            raise SettingsError(f"Cannot read settings {self.path}: {exc}") from exc
        return LanguageSettings.from_mapping(value)

    def save(self, settings: LanguageSettings) -> None:
        if not isinstance(settings, LanguageSettings):
            raise TypeError("settings must be a LanguageSettings instance")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(settings.as_dict(), ensure_ascii=False, indent=2) + "\n"
        temporary_name: str | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=self.path.parent,
                prefix=self.path.name + ".",
                suffix=".tmp",
                delete=False,
            ) as handle:
                temporary_name = handle.name
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary_name, self.path)
        finally:
            if temporary_name and os.path.exists(temporary_name):
                os.unlink(temporary_name)

    def set_text_lang(self, text_lang: str) -> LanguageSettings:
        """Change only TEXT; AUDIO is loaded and saved unchanged."""
        current = self.load()
        updated = replace(current, text_lang=text_lang)
        self.save(updated)
        return updated

    def set_audio_lang(self, audio_lang: str) -> LanguageSettings:
        """Change only AUDIO; TEXT is loaded and saved unchanged."""
        current = self.load()
        updated = replace(current, audio_lang=audio_lang)
        self.save(updated)
        return updated

    def update(
        self,
        *,
        text_lang: str | None = None,
        audio_lang: str | None = None,
    ) -> LanguageSettings:
        """Update one or both axes in one explicit transaction.

        The standalone UI uses the two setters above.  This method is useful
        for batch imports; omitting an axis never changes it implicitly.
        """
        current = self.load()
        updated = current
        if text_lang is not None:
            updated = replace(updated, text_lang=text_lang)
        if audio_lang is not None:
            updated = replace(updated, audio_lang=audio_lang)
        self.save(updated)
        return updated


def load_settings(path: str | os.PathLike[str]) -> LanguageSettings:
    return SettingsStore(path).load()


def save_settings(path: str | os.PathLike[str], settings: LanguageSettings) -> None:
    SettingsStore(path).save(settings)
