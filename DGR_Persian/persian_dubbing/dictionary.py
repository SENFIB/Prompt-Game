"""Persistent, editable pronunciation dictionary.

The dictionary is a JSON file so it can be edited by hand, diffed in git, and
reused across every scene and every regeneration run.  Entries are looked up by
word and optionally narrowed by language and context; the highest-priority
matching entry wins.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Iterable


@dataclass
class DictionaryEntry:
    word: str
    lang: str = "fa"
    phonetic: str = ""
    ipa: str = ""
    context: str | None = None
    priority: int = 100
    notes: str = ""

    def matches(self, word: str, lang: str | None, context: str | None) -> bool:
        if self.word.lower() != word.lower():
            return False
        if lang and self.lang and self.lang != lang:
            return False
        if context and self.context:
            return self.context.lower() in context.lower()
        return True


@dataclass
class LookupResult:
    word: str
    entry: DictionaryEntry | None
    source: str  # "dictionary" | "lexicon" | "none"


class PronunciationDictionary:
    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path) if path else None
        self.entries: list[DictionaryEntry] = []
        self._index: dict[str, list[DictionaryEntry]] = {}

    # --- persistence ---------------------------------------------------------
    def load(self, path: str | Path | None = None) -> "PronunciationDictionary":
        target = Path(path) if path else self.path
        if not target or not target.exists():
            return self
        payload = json.loads(target.read_text(encoding="utf-8"))
        raw = payload.get("entries", payload if isinstance(payload, list) else [])
        self.entries = [
            DictionaryEntry(**{k: v for k, v in item.items() if k in DictionaryEntry.__dataclass_fields__})
            for item in raw
        ]
        self._reindex()
        return self

    def save(self, path: str | Path | None = None) -> Path:
        target = Path(path) if path else self.path
        if not target:
            raise ValueError("no dictionary path supplied")
        target.parent.mkdir(parents=True, exist_ok=True)
        payload = {"version": 1, "entries": [asdict(e) for e in self.entries]}
        target.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        return target

    def _reindex(self) -> None:
        self._index = {}
        for entry in self.entries:
            self._index.setdefault(entry.word.lower(), []).append(entry)

    # --- editing -------------------------------------------------------------
    def add(self, entry: DictionaryEntry, *, replace: bool = False) -> None:
        if replace:
            self.entries = [
                e for e in self.entries
                if not (e.word.lower() == entry.word.lower() and e.context == entry.context)
            ]
        self.entries.append(entry)
        self._reindex()

    def update(self, word: str, **fields) -> bool:
        matches = [e for e in self.entries if e.word.lower() == word.lower()]
        if not matches:
            return False
        for entry in matches:
            for key, value in fields.items():
                if key in DictionaryEntry.__dataclass_fields__:
                    setattr(entry, key, value)
        self._reindex()
        return True

    def remove(self, word: str) -> int:
        before = len(self.entries)
        self.entries = [e for e in self.entries if e.word.lower() != word.lower()]
        self._reindex()
        return before - len(self.entries)

    def merge(self, other: Iterable[DictionaryEntry], *, replace: bool = False) -> int:
        count = 0
        for entry in other:
            self.add(entry, replace=replace)
            count += 1
        return count

    # --- lookup --------------------------------------------------------------
    def lookup(self, word: str, lang: str | None = None, context: str | None = None) -> LookupResult:
        candidates = self._index.get(word.lower(), [])
        if not candidates:
            return LookupResult(word, None, "none")
        scored: list[tuple[int, DictionaryEntry]] = []
        for entry in candidates:
            score = entry.priority
            if lang and entry.lang == lang:
                score += 10
            if context and entry.context and entry.context.lower() in context.lower():
                score += 25
            scored.append((score, entry))
        scored.sort(key=lambda pair: pair[0], reverse=True)
        return LookupResult(word, scored[0][1], "dictionary")

    def as_phonetic_map(self, lang: str | None = None) -> dict[str, str]:
        """Flat mapping word -> phonetic for G2P's fast path."""
        out: dict[str, str] = {}
        for entry in self.entries:
            if lang and entry.lang != lang:
                continue
            out[entry.word.lower()] = entry.phonetic or entry.ipa
        return out

    def __len__(self) -> int:
        return len(self.entries)
