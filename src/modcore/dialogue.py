"""Dialogue inventory validation and reporting (no audio generation)."""

from __future__ import annotations

import csv
import json
import math
from collections import Counter
from pathlib import Path
from typing import Any, Iterable, Mapping

from .constants import DIALOGUE_CATEGORIES


class DialogueError(ValueError):
    pass


FIELDNAMES = [
    "line_id",
    "category",
    "speaker",
    "source_text",
    "persian_text",
    "source_asset",
    "source_sha256",
    "source_duration_seconds",
    "target_asset",
    "target_sha256",
    "status",
    "license",
    "notes",
]


def read_inventory(path: str | Path) -> list[dict[str, str]]:
    source = Path(path)
    if source.suffix.lower() == ".json":
        try:
            value = json.loads(source.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise DialogueError(f"Cannot read dialogue inventory: {exc}") from exc
        if isinstance(value, Mapping):
            value = value.get("lines")
        if not isinstance(value, list):
            raise DialogueError("JSON dialogue inventory must contain a lines list")
        rows = value
    else:
        try:
            with source.open("r", encoding="utf-8-sig", newline="") as handle:
                rows = list(csv.DictReader(handle))
        except (OSError, csv.Error) as exc:
            raise DialogueError(f"Cannot read dialogue inventory: {exc}") from exc
    result: list[dict[str, str]] = []
    for index, row in enumerate(rows):
        if not isinstance(row, Mapping):
            raise DialogueError(f"Dialogue row {index} must be an object")
        result.append({str(key): "" if row.get(key) is None else str(row.get(key)) for key in FIELDNAMES})
    return result


def write_inventory(path: str | Path, rows: Iterable[Mapping[str, Any]]) -> None:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDNAMES, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in FIELDNAMES})


def validate_inventory(rows: Iterable[Mapping[str, Any]]) -> list[str]:
    """Return validation errors; an empty inventory is valid but incomplete."""
    errors: list[str] = []
    seen: set[str] = set()
    for index, row in enumerate(rows):
        line_id = str(row.get("line_id", "")).strip()
        if not line_id:
            errors.append(f"row {index}: missing line_id")
        elif line_id in seen:
            errors.append(f"row {index}: duplicate line_id {line_id}")
        seen.add(line_id)
        category = str(row.get("category", "")).strip()
        if category not in DIALOGUE_CATEGORIES:
            errors.append(f"{line_id or index}: unknown category {category!r}")
        for field in (
            "speaker",
            "source_text",
            "source_asset",
            "source_sha256",
            "source_duration_seconds",
            "status",
            "license",
        ):
            if not str(row.get(field, "")).strip():
                errors.append(f"{line_id or index}: missing {field}")
        for field in ("source_sha256", "target_sha256"):
            value = str(row.get(field, "")).strip()
            if value and (len(value) != 64 or any(c not in "0123456789abcdefABCDEF" for c in value)):
                errors.append(f"{line_id or index}: invalid {field}")
        duration = str(row.get("source_duration_seconds", "")).strip()
        if duration:
            try:
                seconds = float(duration)
                if not math.isfinite(seconds) or seconds < 0:
                    raise ValueError
            except ValueError:
                errors.append(f"{line_id or index}: invalid source_duration_seconds")
        if str(row.get("status", "")).strip() not in {
            "needs_translation",
            "needs_recording",
            "recorded",
            "ready",
            "rejected",
        }:
            errors.append(f"{line_id or index}: invalid status")
        if str(row.get("status", "")).strip() in {"recorded", "ready"}:
            for field in ("persian_text", "target_asset", "target_sha256"):
                if not str(row.get(field, "")).strip():
                    errors.append(f"{line_id or index}: {field} required for {row.get('status')}")
    return errors


def inventory_report(rows: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    materialized = list(rows)
    errors = validate_inventory(materialized)
    statuses = Counter(str(row.get("status", "")).strip() or "missing" for row in materialized)
    return {
        "lines": len(materialized),
        "statuses": dict(sorted(statuses.items())),
        "translated": sum(bool(str(row.get("persian_text", "")).strip()) for row in materialized),
        "audio_ready": sum(str(row.get("status", "")).strip() in {"recorded", "ready"} for row in materialized),
        "errors": errors,
        "complete": bool(materialized) and not errors and statuses.get("ready", 0) == len(materialized),
    }
