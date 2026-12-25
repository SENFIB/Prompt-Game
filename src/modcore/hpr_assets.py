"""Build a read-only inventory of HPR Speech audio references and local SPS files."""

from __future__ import annotations

import csv
import hashlib
import json
from dataclasses import asdict
from pathlib import Path
from typing import Any, Mapping

from .hpr_sps import SpsFormatError, read_sps_header


class AssetInventoryError(ValueError):
    """Raised for an invalid speech inventory or unusable local input directory."""


CSV_FIELDS = [
    "audio_id",
    "languages",
    "reference_count",
    "wording_ids",
    "local_status",
    "local_paths",
    "size_bytes",
    "sha256",
    "codec",
    "channels",
    "sample_rate",
    "num_samples",
    "duration_seconds",
]


def _integer(value: Any, context: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise AssetInventoryError(f"{context}: expected a non-negative integer")
    return value


def _provenance(record: Mapping[str, Any], language: str) -> dict[str, Any]:
    return {
        "language": language,
        "source": str(record.get("source", "")),
        "object_offset": str(record.get("object_offset", "")),
        "script_line_id": record.get("script_line_id"),
        "wording_id": record.get("wording_id", 0),
    }


def _hash_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def _relative(path: Path, root: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return str(path)


def _local_file_record(path: Path, root: Path, audio_id: int) -> dict[str, Any]:
    record: dict[str, Any] = {
        "id": audio_id,
        "path": _relative(path, root),
        "size_bytes": path.stat().st_size,
        "sha256": _hash_file(path),
    }
    try:
        record["header"] = asdict(read_sps_header(path))
    except (OSError, SpsFormatError) as exc:
        # Keep the hash and size even when the header is unsupported or malformed.
        record["error"] = str(exc)
    return record


def scan_local_sps(root: str | Path) -> tuple[dict[int, list[dict[str, Any]]], list[str]]:
    """Scan numeric SPS files without choosing between duplicate IDs.

    Returns files grouped by numeric ID and a list of non-numeric SPS paths.
    Header errors are retained in each file record rather than hiding a file.
    """

    source_root = Path(root)
    if not source_root.is_dir():
        raise AssetInventoryError(f"SPS root is not a directory: {source_root}")
    grouped: dict[int, list[dict[str, Any]]] = {}
    non_numeric: list[str] = []
    paths = sorted(
        (path for path in source_root.rglob("*") if path.is_file() and path.suffix.lower() == ".sps"),
        key=lambda path: path.as_posix(),
    )
    for path in paths:
        if not path.stem.isdigit():
            non_numeric.append(_relative(path, source_root))
            continue
        audio_id = int(path.stem)
        grouped.setdefault(audio_id, []).append(_local_file_record(path, source_root, audio_id))
    return grouped, non_numeric


def build_asset_inventory(inventory: Mapping[str, Any], sps_root: str | Path | None = None) -> dict[str, Any]:
    """Return a JSON-serializable inventory containing IDs, not game dialogue text."""

    records = inventory.get("records")
    if not isinstance(records, list):
        raise AssetInventoryError("speech inventory must contain a records list")

    references: dict[int, list[dict[str, Any]]] = {}
    zero_references: list[dict[str, Any]] = []
    languages: set[str] = set()
    zero_wording_with_audio: list[dict[str, Any]] = []
    for index, original in enumerate(records):
        if not isinstance(original, Mapping):
            raise AssetInventoryError(f"record {index}: expected an object")
        record = dict(original)
        wording_id = _integer(record.get("wording_id", 0), f"record {index} wording_id")
        audio = record.get("audio")
        if not isinstance(audio, Mapping):
            raise AssetInventoryError(f"record {index}: audio must be an object")
        record_nonzero_audio = False
        for raw_language, raw_values in audio.items():
            language = str(raw_language)
            languages.add(language)
            if not isinstance(raw_values, list):
                raise AssetInventoryError(f"record {index} {language}: audio value must be a list")
            for raw_value in raw_values:
                value = _integer(raw_value, f"record {index} {language} audio ID")
                provenance = _provenance(record, language)
                provenance["wording_id"] = wording_id
                if value == 0:
                    zero_references.append(provenance)
                    continue
                record_nonzero_audio = True
                references.setdefault(value, []).append(provenance)
        if wording_id == 0 and record_nonzero_audio:
            zero_wording_with_audio.append(
                {
                    "source": str(record.get("source", "")),
                    "object_offset": str(record.get("object_offset", "")),
                    "script_line_id": record.get("script_line_id"),
                }
            )

    grouped: dict[int, list[dict[str, Any]]] = {}
    non_numeric: list[str] = []
    if sps_root is not None:
        grouped, non_numeric = scan_local_sps(sps_root)

    assets: list[dict[str, Any]] = []
    for audio_id in sorted(references):
        refs = references[audio_id]
        local_files = grouped.get(audio_id, [])
        if sps_root is None:
            local_status = "not_checked"
        elif not local_files:
            local_status = "missing_local"
        elif len(local_files) > 1:
            local_status = "ambiguous_local"
        elif "error" in local_files[0]:
            local_status = "invalid_local"
        else:
            local_status = "available"
        assets.append(
            {
                "id": audio_id,
                "languages": sorted({ref["language"] for ref in refs}),
                "reference_count": len(refs),
                "wording_ids": sorted({ref["wording_id"] for ref in refs}),
                "references": refs,
                "local_status": local_status,
                "local_files": local_files,
            }
        )

    referenced_ids = set(references)
    local_ids = set(grouped)
    local_file_count = sum(len(files) for files in grouped.values())
    referenced_local_file_count = sum(len(grouped[audio_id]) for audio_id in referenced_ids & local_ids)
    unreferenced_local_files = [
        file_record
        for audio_id in sorted(local_ids - referenced_ids)
        for file_record in grouped[audio_id]
    ]
    invalid_local_files = [
        file_record
        for files in grouped.values()
        for file_record in files
        if "error" in file_record
    ]
    unique_by_language = {
        language: len(
            {
                audio_id
                for audio_id, refs in references.items()
                if any(ref["language"] == language for ref in refs)
            }
        )
        for language in sorted(languages)
    }
    counts = {
        "speech_records": len(records),
        "unique_audio_ids": len(references),
        "unique_audio_ids_by_language": unique_by_language,
        "audio_references": sum(len(refs) for refs in references.values()) + len(zero_references),
        "nonzero_audio_references": sum(len(refs) for refs in references.values()),
        "zero_audio_references": len(zero_references),
        "zero_wording_records_with_audio": len(zero_wording_with_audio),
        "local_scan_performed": sps_root is not None,
        "local_sps_files": local_file_count if sps_root is not None else 0,
        "local_sps_ids": len(local_ids) if sps_root is not None else 0,
        "referenced_ids_with_local_file": len(referenced_ids & local_ids) if sps_root is not None else 0,
        "referenced_ids_without_local_file": len(referenced_ids - local_ids) if sps_root is not None else len(references),
        "referenced_ids_with_ambiguous_local_files": sum(
            len(grouped.get(audio_id, [])) > 1 for audio_id in references
        ) if sps_root is not None else 0,
        "referenced_local_files": referenced_local_file_count if sps_root is not None else 0,
        "unreferenced_local_files": len(unreferenced_local_files) if sps_root is not None else 0,
        "invalid_local_files": len(invalid_local_files) if sps_root is not None else 0,
        "non_numeric_sps_files": len(non_numeric) if sps_root is not None else 0,
    }
    return {
        "schema_version": 1,
        "format": "hpr-speech-asset-inventory-v1",
        "counts": counts,
        "assets": assets,
        "zero_references": zero_references,
        "zero_wording_records_with_audio": zero_wording_with_audio,
        "unreferenced_local_files": unreferenced_local_files,
        "non_numeric_sps_files": non_numeric,
        "note": "IDs and local file metadata only; presence in this report does not prove playback compatibility. Without sps_root, local_status is not_checked and local counts are zero.",
    }


def write_asset_json(path: str | Path, inventory: Mapping[str, Any]) -> None:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(inventory, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")


def write_asset_csv(path: str | Path, inventory: Mapping[str, Any]) -> None:
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS)
        writer.writeheader()
        for asset in inventory.get("assets", []):
            files = asset.get("local_files", [])
            one = files[0] if len(files) == 1 else None
            header = one.get("header", {}) if one else {}
            writer.writerow(
                {
                    "audio_id": asset["id"],
                    "languages": ";".join(asset["languages"]),
                    "reference_count": asset["reference_count"],
                    "wording_ids": ";".join(str(value) for value in asset["wording_ids"]),
                    "local_status": asset["local_status"],
                    "local_paths": ";".join(file["path"] for file in files),
                    "size_bytes": one.get("size_bytes", "") if one else "",
                    "sha256": one.get("sha256", "") if one else "",
                    "codec": header.get("codec", ""),
                    "channels": header.get("channels", ""),
                    "sample_rate": header.get("sample_rate", ""),
                    "num_samples": header.get("num_samples", ""),
                    "duration_seconds": header.get("duration_seconds", ""),
                }
            )


__all__ = [
    "AssetInventoryError",
    "CSV_FIELDS",
    "build_asset_inventory",
    "scan_local_sps",
    "write_asset_csv",
    "write_asset_json",
]
