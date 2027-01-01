#!/usr/bin/env python3
"""Apply a translations CSV to the parsed Days Gone localization JSON.

Inputs
------
--source-json   Everything.en.json  (list of namespaces, produced by the
                extraction step; each item has key/hash/value)
--translations  translations.csv   (columns: English, Persian, ...)
--output-dir    where Everything.fa.json / .csv / QA.json / Missing.txt land
--locres-out    optional: also emit Everything.fa.locres built from the JSON
--dictionary    optional pronunciation dictionary (used only for QA warnings)

The English source text is never rewritten.  Persian values are normalised
(Persian yeh/kaf, Persian digits) and checked for placeholder integrity.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from persian_dubbing.dictionary import PronunciationDictionary
from persian_dubbing.normalize import normalize_persian, normalize_persian_digits, protected_spans
from persian_dubbing.locres import dump_locres
from persian_dubbing.qa import validate_result
from persian_dubbing.pronunciation import PronunciationPipeline


def load_translations(path: Path) -> dict[str, str]:
    mapping: dict[str, str] = {}
    with path.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            source = (row.get("English") or "").strip()
            target = (row.get("Persian") or "").strip()
            if source and target:
                mapping.setdefault(source, target)
    return mapping


def mask_and_convert(value: str) -> tuple[str, list[str]]:
    issues: list[str] = []
    spans = protected_spans(value)
    chars = list(value)
    for index, ch in enumerate(chars):
        if any(start <= index < end for start, end in spans):
            continue
        chars[index] = ch.translate(
            str.maketrans(
                {**{str(i): "۰۱۲۳۴۵۶۷۸۹"[i] for i in range(10)},
                 **{chr(0x0660 + i): "۰۱۲۳۴۵۶۷۸۹"[i] for i in range(10)},
                 **{chr(0x06F0 + i): "۰۱۲۳۴۵۶۷۸۹"[i] for i in range(10)}}
            )
        )
    return normalize_persian("".join(chars)), issues


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-json", required=True, type=Path)
    parser.add_argument("--translations", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--locres-out", type=Path)
    parser.add_argument("--dictionary", type=Path)
    args = parser.parse_args()

    namespaces = json.loads(args.source_json.read_text(encoding="utf-8"))
    mapping = load_translations(args.translations)
    args.output_dir.mkdir(parents=True, exist_ok=True)

    dictionary = PronunciationDictionary(args.dictionary) if args.dictionary else PronunciationDictionary()
    if args.dictionary:
        dictionary.load()
    pipeline = PronunciationPipeline(dictionary)

    translated = 0
    missing = 0
    missing_rows: list[tuple[str, str]] = []
    qa_issues: list[dict] = []
    report_rows: list[dict] = []

    output_namespaces: list[dict] = []
    for namespace in namespaces:
        out_items: list[dict] = []
        for item in namespace.get("items", []):
            source = item.get("value", "")
            target = mapping.get(source.strip(), "")
            if target:
                converted, _ = mask_and_convert(target)
                translated += 1
                result = pipeline.process(converted)
                issues = validate_result(result)
                if issues:
                    qa_issues.append(
                        {"key": item.get("key"), "source": source, "issues": issues}
                    )
                report_rows.append(
                    {"key": item.get("key"), "source": source, "persian": converted,
                     "status": "ok" if not issues else "review"}
                )
            else:
                converted = source  # fallback: keep English so the game never shows blank text
                missing += 1
                missing_rows.append((item.get("key", ""), source))
                report_rows.append(
                    {"key": item.get("key"), "source": source, "persian": "", "status": "missing"}
                )
            out_items.append(
                {
                    "key": item.get("key"),
                    "key_wide": item.get("key_wide"),
                    "hash": item.get("hash"),
                    "value": converted,
                    "value_wide": item.get("value_wide"),
                }
            )
        output_namespaces.append({"name": namespace.get("name", ""), "items": out_items})

    (args.output_dir / "Everything.fa.json").write_text(
        json.dumps(output_namespaces, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    with (args.output_dir / "Everything.fa.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["Namespace", "Key", "SourceHash", "English", "Persian"])
        for namespace, original in zip(output_namespaces, namespaces):
            for out_item, original_item in zip(namespace["items"], original.get("items", [])):
                writer.writerow(
                    [namespace["name"], out_item["key"], out_item["hash"],
                     original_item.get("value", ""), out_item["value"]]
                )

    if args.locres_out:
        args.locres_out.parent.mkdir(parents=True, exist_ok=True)
        args.locres_out.write_bytes(dump_locres(output_namespaces))

    with (args.output_dir / "Translation_Report.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["key", "source", "persian", "status"])
        writer.writeheader()
        writer.writerows(report_rows)

    (args.output_dir / "Missing.txt").write_text(
        "\n".join(f"{key}\t{source}" for key, source in missing_rows) + ("\n" if missing_rows else ""),
        encoding="utf-8",
    )

    qa = {
        "namespaces": len(output_namespaces),
        "items": translated + missing,
        "translated": translated,
        "missing": missing,
        "qa_issues": len(qa_issues),
        "qa_detail": qa_issues,
        "complete": missing == 0,
    }
    (args.output_dir / "QA.json").write_text(
        json.dumps(qa, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps({k: qa[k] for k in ("items", "translated", "missing", "qa_issues", "complete")},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
