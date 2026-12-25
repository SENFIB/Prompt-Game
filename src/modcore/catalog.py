"""Validation and packaging helpers for logical localization catalogs.

A catalog contains source entries and a translation mapping.  Game-specific
IDs and text must come from an actual extraction; this module never invents
them.  Persian logical text is kept separate from optional visual (pre-shaped)
output so a renderer's behavior can be tested without destroying the source.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path
from typing import Any, Iterable, Mapping

from .constants import TEXT_CATEGORIES
from .shaping import shape_logical_to_visual

SCHEMA_VERSION = 1
_PLACEHOLDER_PATTERNS = (
    re.compile(r"\{[A-Za-z_][A-Za-z0-9_]*\}"),
    re.compile(r"%\([A-Za-z_][A-Za-z0-9_]*\)[sdif]"),
    re.compile(r"%(?:\d+\$)?[sdif]"),
)


class CatalogError(ValueError):
    """Raised when a source or translation catalog is malformed."""


def read_json(path: str | Path) -> Any:
    try:
        with Path(path).open("r", encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, json.JSONDecodeError) as exc:
        raise CatalogError(f"Cannot read JSON catalog {path}: {exc}") from exc


def write_json(path: str | Path, value: Any) -> None:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", encoding="utf-8") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


def placeholders(text: str) -> Counter[str]:
    """Return placeholder tokens that a translation must preserve."""
    found: Counter[str] = Counter()
    for pattern in _PLACEHOLDER_PATTERNS:
        found.update(pattern.findall(text))
    return found


def _entries(value: Mapping[str, Any], kind: str) -> list[Mapping[str, Any]]:
    entries = value.get("entries")
    if not isinstance(entries, list):
        raise CatalogError(f"{kind} catalog entries must be a list")
    result: list[Mapping[str, Any]] = []
    seen: set[str] = set()
    for index, entry in enumerate(entries):
        if not isinstance(entry, Mapping):
            raise CatalogError(f"{kind} entry {index} must be an object")
        entry_id = entry.get("id")
        if not isinstance(entry_id, str) or not entry_id.strip():
            raise CatalogError(f"{kind} entry {index} has no valid id")
        if entry_id in seen:
            raise CatalogError(f"Duplicate {kind} entry id: {entry_id}")
        seen.add(entry_id)
        result.append(entry)
    return result


def validate_source(value: Mapping[str, Any]) -> None:
    if not isinstance(value, Mapping):
        raise CatalogError("Source catalog root must be an object")
    if value.get("schema_version") != SCHEMA_VERSION:
        raise CatalogError("Unsupported source catalog schema_version")
    if value.get("source_language") != "en":
        raise CatalogError("This source catalog expects source_language='en'")
    for entry in _entries(value, "source"):
        if not isinstance(entry.get("source"), str) or not entry["source"]:
            raise CatalogError(f"Source entry {entry['id']} has no source text")
        if not isinstance(entry.get("category"), str) or not entry["category"]:
            raise CatalogError(f"Source entry {entry['id']} has no category")


def _translation_mapping(value: Mapping[str, Any]) -> Mapping[str, str]:
    translations = value.get("translations")
    if not isinstance(translations, Mapping):
        raise CatalogError("Translation catalog translations must be an object")
    result: dict[str, str] = {}
    for key, text in translations.items():
        if not isinstance(key, str) or not isinstance(text, str):
            raise CatalogError("Translation keys and values must be strings")
        result[key] = text
    return result


def validate_translation(
    source: Mapping[str, Any],
    translation: Mapping[str, Any],
    *,
    require_complete: bool = True,
) -> dict[str, Any]:
    """Validate a translation and return a deterministic coverage report.

    Empty translations are reported as missing.  Identical source/target text
    is allowed because names and technical terms can legitimately remain
    unchanged.
    """
    validate_source(source)
    if not isinstance(translation, Mapping):
        raise CatalogError("Translation catalog root must be an object")
    if translation.get("schema_version") != SCHEMA_VERSION:
        raise CatalogError("Unsupported translation catalog schema_version")
    if translation.get("target_language") != "fa":
        raise CatalogError("This translation catalog expects target_language='fa'")
    translated = _translation_mapping(translation)
    source_entries = _entries(source, "source")
    source_ids = {entry["id"] for entry in source_entries}
    missing = sorted(source_ids - set(translated))
    extra = sorted(set(translated) - source_ids)
    empty = sorted(key for key in source_ids & set(translated) if not translated[key].strip())
    placeholder_mismatches: list[dict[str, Any]] = []
    category_counts: Counter[str] = Counter()
    translated_count = 0
    for entry in source_entries:
        entry_id = entry["id"]
        category_counts[entry["category"]] += 1
        if entry_id not in translated or not translated[entry_id].strip():
            continue
        translated_count += 1
        expected = placeholders(entry["source"])
        actual = placeholders(translated[entry_id])
        if expected != actual:
            placeholder_mismatches.append(
                {
                    "id": entry_id,
                    "expected": sorted(expected.elements()),
                    "actual": sorted(actual.elements()),
                }
            )
    report: dict[str, Any] = {
        "source_entries": len(source_entries),
        "translated_entries": translated_count,
        "missing": missing,
        "extra": extra,
        "empty": empty,
        "placeholder_mismatches": placeholder_mismatches,
        "categories": dict(sorted(category_counts.items())),
        # An empty extraction template is not a completed game package.
        "complete": bool(source_entries)
        and not (missing or extra or empty or placeholder_mismatches),
    }
    if require_complete and not report["complete"]:
        raise CatalogError(f"Incomplete translation catalog: {report}")
    return report


def make_visual_catalog(
    source: Mapping[str, Any], translation: Mapping[str, Any]
) -> dict[str, str]:
    """Return pre-shaped visual strings without changing logical translations."""
    validate_source(source)
    translated = _translation_mapping(translation)
    visual: dict[str, str] = {}
    for entry in _entries(source, "source"):
        entry_id = entry["id"]
        if entry_id in translated and translated[entry_id].strip():
            visual[entry_id] = shape_logical_to_visual(translated[entry_id])
    return visual


def category_coverage(entries: Iterable[Mapping[str, Any]]) -> dict[str, int]:
    counts = Counter(entry["category"] for entry in entries)
    # Include known categories with zero entries so an extraction report shows
    # exactly which requested areas still need game data.
    for category in TEXT_CATEGORIES:
        counts.setdefault(category, 0)
    return dict(sorted(counts.items()))
