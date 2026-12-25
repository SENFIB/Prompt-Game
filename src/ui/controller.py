"""Headless controller shared by the configuration UI and CLI."""

from __future__ import annotations

from modcore.settings import LanguageSettings, SettingsStore, all_language_combinations


class ConfigController:
    def __init__(self, store: SettingsStore):
        self.store = store

    @property
    def current(self) -> LanguageSettings:
        return self.store.load()

    def set_text(self, value: str) -> LanguageSettings:
        return self.store.set_text_lang(value)

    def set_audio(self, value: str) -> LanguageSettings:
        return self.store.set_audio_lang(value)

    def apply(self, text_lang: str, audio_lang: str) -> LanguageSettings:
        """Apply two explicit UI values; neither is inferred from the other."""
        # Constructing first validates both before any write.
        requested = LanguageSettings(text_lang=text_lang, audio_lang=audio_lang)
        return self.store.update(
            text_lang=requested.text_lang, audio_lang=requested.audio_lang
        )

    def combinations(self) -> list[LanguageSettings]:
        return list(all_language_combinations())
