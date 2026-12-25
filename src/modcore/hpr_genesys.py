"""Read-only research parser for the supplied NFS HPR Genesys DATs.

This module is intentionally separate from the installer.  It supports the
small ``ScriptLine``/``Speech`` subset needed to inventory dialogue references
in an already unpacked HPR ``GAMELOGIC`` directory.  The layout was checked
against the supplied 2020 HPR files; it is not a promise of compatibility with
another game, platform, or build.

No game file is written by this module.  In particular, an ``Audio`` value is
an ID read from a Genesys resource-ID list, not a claim that the wording ID and
audio ID are interchangeable.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping


# HPR PC Genesys definition header: IIQIB51s (little endian).
_DEFINITION_HEADER = struct.Struct("<IIQIB51s")
_DEFINITION_FIELD = struct.Struct("<IIIII")
_LIST_HEADER_SIZE = 16
_VARIABLE_ARRAY = 0x1000
_VARIABLE_ARRAY_MASK = 0xFFF
_INSTANCE = 0x8
_RESOURCE_ID = 0x7

# Property IDs are CRC32 values used by the HPR Genesys schema.  Short strings
# use the engine's masked CRC representation; these are the values stored in
# the definition files, not hashes calculated with a different CRC variant.
ACTUAL_WORDING_ID = 0xC06DB8F5
LANGUAGE_FIELD_IDS = {
    0x01B82438: "de",
    0x064C8B8E4: "en_US",
    0x0671C52E2: "es",
    0x01A2815DC: "fr",
    0x0E12611CA: "it",
    0x09C1256E0: "ja",
    0x094A7CD1D: "ru",
}
TARGET_OBJECT_NAMES = frozenset({"ScriptLine", "Speech"})


class HprGenesysError(ValueError):
    """Raised when a supported HPR structure is malformed or ambiguous."""


@dataclass(frozen=True)
class FieldDefinition:
    id: int
    type: int
    length: int
    offset: int
    size: int

    @property
    def is_list(self) -> bool:
        return bool(self.type & _VARIABLE_ARRAY)

    @property
    def base_type(self) -> int:
        return self.type & _VARIABLE_ARRAY_MASK


@dataclass(frozen=True)
class ObjectDefinition:
    obj_def_id: int
    obj_id: int
    name: str
    fields: tuple[FieldDefinition, ...]
    obj_ref_index: int

    def schema_signature(self) -> tuple:
        # The table offset can differ between otherwise identical resources.
        # Compare the semantic schema and identity, not that file offset.
        return (
            self.obj_def_id,
            self.obj_id,
            self.name,
            self.obj_ref_index,
            self.fields,
        )

    @classmethod
    def from_bytes(cls, data: bytes, source: Path | str = "<memory>") -> "ObjectDefinition":
        if len(data) < _DEFINITION_HEADER.size:
            raise HprGenesysError(f"{source}: truncated Genesys definition header")
        obj_def_id, obj_id, fields_offset, field_count, ref_index, raw_name = _DEFINITION_HEADER.unpack_from(data)
        raw_name = raw_name.split(b"\0", 1)[0]
        try:
            name = raw_name.decode("ascii")
        except UnicodeDecodeError as exc:
            raise HprGenesysError(f"{source}: non-ASCII Genesys object name") from exc
        if not name:
            raise HprGenesysError(f"{source}: empty Genesys object name")
        # Callers can inspect the name before deciding whether this is a target
        # definition.  Full field validation is done by from_bytes_strict.
        return cls(obj_def_id, obj_id, name, (), ref_index)

    @classmethod
    def from_bytes_strict(cls, data: bytes, source: Path | str = "<memory>") -> "ObjectDefinition":
        header = cls.from_bytes(data, source)
        _, _, fields_offset, field_count, _, _ = _DEFINITION_HEADER.unpack_from(data)
        fields_end = fields_offset + field_count * _DEFINITION_FIELD.size
        if fields_offset < _DEFINITION_HEADER.size or fields_end > len(data):
            raise HprGenesysError(f"{source}: field table is outside the definition")
        fields = []
        for index in range(field_count):
            values = _DEFINITION_FIELD.unpack_from(data, fields_offset + index * _DEFINITION_FIELD.size)
            field = FieldDefinition(*values)
            if field.length < 1 or field.size < 1:
                raise HprGenesysError(f"{source}: invalid field {field.id:#x}")
            fields.append(field)
        return ObjectDefinition(header.obj_def_id, header.obj_id, header.name, tuple(fields), header.obj_ref_index)


@dataclass
class ParsedField:
    definition: FieldDefinition
    values: list[int]
    objects: list["ParsedObject | None"]
    raw: bytes = b""

    @property
    def value(self) -> int | None:
        return self.values[0] if len(self.values) == 1 else None


@dataclass
class ParsedObject:
    definition: ObjectDefinition
    offset: int
    instance_id: int
    fields: list[ParsedField]

    def field(self, field_id: int) -> ParsedField | None:
        for field in self.fields:
            if field.definition.id == field_id:
                return field
        return None


class _ObjectParser:
    """Parse only objects reachable from a target ScriptLine root."""

    def __init__(self, data: bytes, definitions: Mapping[int, ObjectDefinition], script_line_ids: set[int]):
        self.data = data
        self.definitions = definitions
        self.script_line_ids = script_line_ids
        self.speech_objects: list[ParsedObject] = []
        self._active_offsets: set[int] = set()

    def _need(self, offset: int, size: int, context: str) -> None:
        if offset < 0 or size < 0 or offset + size > len(self.data):
            raise HprGenesysError(f"{context}: offset {offset:#x} + {size} bytes is outside the instance")

    def _uint(self, offset: int, size: int, context: str) -> int:
        self._need(offset, size, context)
        return int.from_bytes(self.data[offset : offset + size], "little")

    def parse_root(self) -> ParsedObject | None:
        if len(self.data) < 0x20:
            raise HprGenesysError("truncated Genesys instance header")
        root_def_id = self._uint(0x18, 4, "root header")
        if root_def_id not in self.script_line_ids:
            return None
        return self.parse_object(0)

    def parse_object(self, offset: int) -> ParsedObject:
        if offset in self._active_offsets:
            raise HprGenesysError(f"cyclic Genesys instance reference at {offset:#x}")
        self._need(offset, 0x20, "object header")
        self._active_offsets.add(offset)
        try:
            def_id = self._uint(offset + 0x18, 4, "object header")
            definition = self.definitions.get(def_id)
            if definition is None:
                raise HprGenesysError(f"object at {offset:#x} references unknown definition {def_id:#x}")
            data_offset = self._uint(offset + 0x10, 8, "object header")
            instance_id = self._uint(offset + 0x1C, 4, "object header")
            parsed = ParsedObject(definition, offset, instance_id, [])
            if definition.name == "Speech":
                self.speech_objects.append(parsed)
            for field_def in definition.fields:
                field_offset = data_offset + field_def.offset
                if field_def.is_list:
                    parsed.fields.append(self._parse_list(field_def, field_offset))
                elif field_def.base_type == _INSTANCE:
                    parsed.fields.append(self._parse_instance(field_def, field_offset))
                else:
                    parsed.fields.append(self._parse_scalar(field_def, field_offset))
            return parsed
        finally:
            self._active_offsets.remove(offset)

    def _parse_list(self, field_def: FieldDefinition, field_offset: int) -> ParsedField:
        context = f"list field {field_def.id:#x}"
        if field_def.length != 1 or field_def.size != _LIST_HEADER_SIZE:
            raise HprGenesysError(f"{context}: expected one 16-byte list header")
        self._need(field_offset, _LIST_HEADER_SIZE, context)
        list_offset = self._uint(field_offset, 8, context)
        count = self._uint(field_offset + 8, 4, context)
        element_size = self._uint(field_offset + 12, 4, context)
        if count == 0:
            return ParsedField(field_def, [], [])
        if element_size not in (1, 2, 4, 8, 16):
            raise HprGenesysError(f"{context}: unsupported element size {element_size}")
        self._need(list_offset, count * element_size, context)
        values = [
            self._uint(list_offset + index * element_size, element_size, context)
            for index in range(count)
        ]
        objects: list[ParsedObject | None] = []
        if field_def.base_type == _INSTANCE:
            for value in values:
                objects.append(self.parse_object(value) if value else None)
        return ParsedField(field_def, values, objects)

    def _parse_instance(self, field_def: FieldDefinition, field_offset: int) -> ParsedField:
        if field_def.size not in (4, 8):
            raise HprGenesysError(f"instance field {field_def.id:#x}: unsupported pointer size")
        values = [
            self._uint(field_offset + index * field_def.size, field_def.size, "instance field")
            for index in range(field_def.length)
        ]
        objects = [self.parse_object(value) if value else None for value in values]
        return ParsedField(field_def, values, objects)

    def _parse_scalar(self, field_def: FieldDefinition, field_offset: int) -> ParsedField:
        size = field_def.size * field_def.length
        self._need(field_offset, size, f"scalar field {field_def.id:#x}")
        raw = self.data[field_offset : field_offset + size]
        values: list[int] = []
        # Resource IDs, integers, enums, booleans, and floats are retained as
        # their raw little-endian values.  Strings and resource handles remain
        # raw because this research subset does not need to interpret them.
        if field_def.base_type in (0, 1, 2, 3, _RESOURCE_ID, 9) and field_def.size in (1, 2, 4, 8):
            values = [
                int.from_bytes(raw[index * field_def.size : (index + 1) * field_def.size], "little")
                for index in range(field_def.length)
            ]
        return ParsedField(field_def, values, [], raw)


def load_target_definitions(gamelogic_root: str | Path) -> tuple[dict[int, ObjectDefinition], set[int]]:
    """Load unique ScriptLine and Speech schemas from an unpacked GAMELOGIC tree."""
    root = Path(gamelogic_root)
    if not root.is_dir():
        raise HprGenesysError(f"GAMELOGIC directory does not exist: {root}")
    by_id: dict[int, ObjectDefinition] = {}
    paths = sorted(root.glob("*/GenesysDefinition/*.dat"))
    for path in paths:
        data = path.read_bytes()
        try:
            header = ObjectDefinition.from_bytes(data, path)
        except HprGenesysError:
            # Unrelated malformed resources are not needed for this targeted
            # inventory.  Target files are validated strictly below.
            continue
        if header.name not in TARGET_OBJECT_NAMES:
            continue
        definition = ObjectDefinition.from_bytes_strict(data, path)
        previous = by_id.get(definition.obj_def_id)
        if previous is not None and previous.schema_signature() != definition.schema_signature():
            raise HprGenesysError(
                f"ambiguous definition {definition.obj_def_id:#x}: {previous.name} schemas differ"
            )
        by_id[definition.obj_def_id] = definition
    names = {definition.name for definition in by_id.values()}
    missing = TARGET_OBJECT_NAMES - names
    if missing:
        raise HprGenesysError(f"missing target Genesys definitions: {', '.join(sorted(missing))}")
    script_line_ids = {definition.obj_def_id for definition in by_id.values() if definition.name == "ScriptLine"}
    return by_id, script_line_ids


def extract_speech_records(gamelogic_root: str | Path) -> dict:
    """Return dialogue references and provenance from unpacked HPR GAMELOGIC."""
    root = Path(gamelogic_root)
    definitions, script_line_ids = load_target_definitions(root)
    records: list[dict] = []
    instance_files = 0
    script_line_files = 0
    for path in sorted(root.glob("*/GenesysInstance/*.dat")):
        instance_files += 1
        parser = _ObjectParser(path.read_bytes(), definitions, script_line_ids)
        try:
            script_line = parser.parse_root()
        except HprGenesysError as exc:
            raise HprGenesysError(f"{path}: {exc}") from exc
        if script_line is None:
            continue
        script_line_files += 1
        for speech in parser.speech_objects:
            wording_field = speech.field(ACTUAL_WORDING_ID)
            if (
                wording_field is None
                or wording_field.definition.base_type != _RESOURCE_ID
                or wording_field.definition.length != 1
                or wording_field.definition.size != 4
            ):
                raise HprGenesysError(f"{path}: Speech at {speech.offset:#x} has no scalar 32-bit resource-ID Actual_Wording")
            audio: dict[str, list[int]] = {}
            for field_id, language in LANGUAGE_FIELD_IDS.items():
                field = speech.field(field_id)
                if (
                    field is None
                    or field.definition.base_type != _RESOURCE_ID
                    or field.definition.length != 1
                    or field.definition.size != _LIST_HEADER_SIZE
                    or not field.definition.is_list
                ):
                    raise HprGenesysError(f"{path}: Speech at {speech.offset:#x} lacks the expected {language} resource-ID list")
                audio[language] = list(field.values)
            records.append(
                {
                    "source": path.relative_to(root).as_posix(),
                    "object_offset": f"{speech.offset:#x}",
                    "script_line_id": script_line.instance_id,
                    "wording_id": wording_field.values[0],
                    "audio": audio,
                }
            )
    nonzero_wording = {record["wording_id"] for record in records if record["wording_id"]}
    nonzero_english_audio = {
        value
        for record in records
        for value in record["audio"]["en_US"]
        if value
    }
    audio_by_wording: dict[int, set[int]] = {}
    for record in records:
        wording_id = record["wording_id"]
        english = record["audio"]["en_US"]
        if wording_id and english not in ([], [0]):
            audio_by_wording.setdefault(wording_id, set()).update(value for value in english if value)
    return {
        "schema_version": 1,
        "format": "hpr-genesys-speech-research-v1",
        "source_root": str(root),
        "counts": {
            "instance_files": instance_files,
            "script_line_files": script_line_files,
            "speech_objects": len(records),
            "nonempty_wording": sum(record["wording_id"] != 0 for record in records),
            "empty_wording": sum(record["wording_id"] == 0 for record in records),
            "nonempty_english_audio": sum(bool(record["audio"]["en_US"]) and record["audio"]["en_US"] != [0] for record in records),
            "empty_english_audio": sum(not record["audio"]["en_US"] or record["audio"]["en_US"] == [0] for record in records),
            "unique_nonzero_wording_ids": len(nonzero_wording),
            "unique_nonzero_english_audio_ids": len(nonzero_english_audio),
            "wording_ids_with_multiple_english_audio": sum(len(values) > 1 for values in audio_by_wording.values()),
            "max_english_audio_per_wording": max((len(values) for values in audio_by_wording.values()), default=0),
        },
        "records": records,
    }


def read_language_file(path: str | Path) -> dict[int, str]:
    """Read an HPR language DAT into an ID -> text mapping.

    HPR stores a count, a 64-bit ID-array pointer, and a 64-bit string-pointer
    array pointer.  Each string-pointer record is a 64-bit UTF-16 offset, a
    32-bit code-unit length, and a 32-bit flags/reserved word.
    """
    source = Path(path)
    data = source.read_bytes()
    if len(data) < 24:
        raise HprGenesysError(f"{source}: truncated language header")
    count = struct.unpack_from("<I", data, 4)[0]
    ids_offset = struct.unpack_from("<Q", data, 8)[0]
    pointers_offset = struct.unpack_from("<Q", data, 16)[0]
    if ids_offset + count * 4 > len(data) or pointers_offset + count * 16 > len(data):
        raise HprGenesysError(f"{source}: language pointer array is outside the file")
    result: dict[int, str] = {}
    for index in range(count):
        string_id = struct.unpack_from("<I", data, ids_offset + index * 4)[0]
        string_offset = struct.unpack_from("<Q", data, pointers_offset + index * 16)[0]
        length = struct.unpack_from("<I", data, pointers_offset + index * 16 + 8)[0]
        if string_offset + length * 2 > len(data):
            raise HprGenesysError(f"{source}: string {string_id} is outside the file")
        text = data[string_offset : string_offset + length * 2].decode("utf-16-le", errors="surrogatepass")
        text = text.rstrip("\x00")
        if string_id in result and result[string_id] != text:
            raise HprGenesysError(f"{source}: conflicting duplicate language ID {string_id}")
        result[string_id] = text
    return result


def add_source_text(inventory: dict, language: Mapping[int, str]) -> dict:
    """Return a copy of an inventory with source text attached to each record."""
    result = dict(inventory)
    records = []
    missing: set[int] = set()
    for original in inventory.get("records", []):
        record = dict(original)
        wording_id = record.get("wording_id", 0)
        if wording_id and wording_id not in language:
            missing.add(wording_id)
        record["source_text"] = language.get(wording_id) if wording_id else None
        records.append(record)
    result["records"] = records
    result["counts"] = dict(inventory.get("counts", {}))
    result["counts"]["language_entries"] = len(language)
    result["counts"]["wording_ids_missing_from_language"] = len(missing)
    result["missing_wording_ids"] = sorted(missing)
    return result


def write_inventory(path: str | Path, inventory: dict) -> None:
    """Write a local research artifact; callers decide whether it may contain text."""
    import json

    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    # ASCII escaping keeps lone UTF-16 surrogates representable in JSON.
    destination.write_text(json.dumps(inventory, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")


__all__ = [
    "ACTUAL_WORDING_ID",
    "HprGenesysError",
    "LANGUAGE_FIELD_IDS",
    "ObjectDefinition",
    "add_source_text",
    "extract_speech_records",
    "read_language_file",
    "write_inventory",
]
