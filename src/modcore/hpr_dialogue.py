"""Adapt recovered HPR dialogue draft mappings to localization catalogs.

The recovered research draft is a bare ``wording_<id>`` to Persian-text
mapping.  The repository's text builder expects a source catalog with an
``entries`` list and a translation catalog with a ``translations`` object.
This module performs only that structural adaptation; it does not translate
text, invent missing source strings, or modify game resources.

The resulting catalogs can contain proprietary game text.  Callers should keep
them in the same ignored research area as the recovered draft.
"""

from __future__ import annotations

from typing import Any, Mapping


class DialogueDraftError(ValueError):
    """Raised when a recovered dialogue draft cannot be adapted safely."""


def parse_wording_line_id(line_id: str) -> int:
    """Return the numeric HPR wording ID from a canonical research line ID."""

    if not isinstance(line_id, str):
        raise DialogueDraftError("Dialogue line IDs must be strings")
    prefix, separator, raw_id = line_id.partition("_")
    if prefix != "wording" or not separator or not raw_id.isascii() or not raw_id.isdigit():
        raise DialogueDraftError(f"Expected wording_<numeric-id>, got {line_id!r}")
    wording_id = int(raw_id)
    if wording_id <= 0:
        raise DialogueDraftError(f"Wording ID must be positive: {line_id!r}")
    return wording_id


def _draft_mapping(value: Any) -> Mapping[str, str]:
    if not isinstance(value, Mapping):
        raise DialogueDraftError("Recovered draft must be a JSON object")
    # Accept both the recovered bare mapping and the builder-style wrapper.
    raw = value.get("translations") if "translations" in value else value
    if not isinstance(raw, Mapping):
        raise DialogueDraftError("Draft translations must be an object")
    for line_id, text in raw.items():
        if not isinstance(line_id, str) or not isinstance(text, str):
            raise DialogueDraftError("Draft line IDs and Persian text must be strings")
    return raw


def adapt_dialogue_draft(
    language: Mapping[int, str],
    draft: Mapping[str, Any],
    *,
    category: str = "subtitles",
    scope: str = "hpr_dialogue_research",
    source_resource: str = "",
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Build source and Persian translation catalogs from a recovered draft.

    Every draft ID must have a non-empty English source string in ``language``.
    Empty Persian values are retained so the existing coverage validator can
    report them explicitly; no placeholder translation is inserted.
    """

    if not isinstance(language, Mapping):
        raise DialogueDraftError("Language DAT mapping must be an object")
    if not isinstance(category, str) or not category.strip():
        raise DialogueDraftError("Category must be a non-empty string")
    if not isinstance(scope, str) or not scope.strip():
        raise DialogueDraftError("Scope must be a non-empty string")
    translations = _draft_mapping(draft)
    entries: list[dict[str, str]] = []
    persian: dict[str, str] = {}
    seen_ids: set[int] = set()
    for line_id, persian_text in translations.items():
        wording_id = parse_wording_line_id(line_id)
        if wording_id in seen_ids:
            raise DialogueDraftError(f"Duplicate numeric wording ID: {wording_id}")
        seen_ids.add(wording_id)
        if wording_id not in language:
            raise DialogueDraftError(f"No English source for {line_id} (ID {wording_id})")
        source_text = language[wording_id]
        if not isinstance(source_text, str) or not source_text:
            raise DialogueDraftError(f"Empty English source for {line_id} (ID {wording_id})")
        entries.append({"id": line_id, "category": category, "source": source_text})
        persian[line_id] = persian_text

    source_catalog: dict[str, Any] = {
        "schema_version": 1,
        "scope": scope,
        "status": "extracted_from_verified_language_dat_pending_review",
        "source_language": "en",
        "entries": entries,
    }
    if source_resource:
        source_catalog["source_resource"] = source_resource
    source_catalog["notes"] = (
        "Only IDs present in the recovered dialogue draft are included. "
        "This is not a complete HPR game-text catalog."
    )
    translation_catalog: dict[str, Any] = {
        "schema_version": 1,
        "scope": scope,
        "status": "draft_pending_native_review",
        "target_language": "fa",
        "translations": persian,
        "notes": "Recovered draft translations; review before any game integration.",
    }
    return source_catalog, translation_catalog


__all__ = ["DialogueDraftError", "adapt_dialogue_draft", "parse_wording_line_id"]
