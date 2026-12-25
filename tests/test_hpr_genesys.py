from __future__ import annotations

import struct
import tempfile
import unittest
from pathlib import Path

from modcore.hpr_genesys import (
    ACTUAL_WORDING_ID,
    HprGenesysError,
    LANGUAGE_FIELD_IDS,
    add_source_text,
    extract_speech_records,
    read_language_file,
)


SCRIPT_LINE_DEF = 0x11111111
SPEECH_DEF = 0x22222222


def definition(obj_def_id: int, obj_id: int, name: str, fields: list[tuple[int, int, int, int, int]], ref: int = 0) -> bytes:
    header = struct.pack("<IIQIB51s", obj_def_id, obj_id, 72, len(fields), ref, name.encode("ascii"))
    return header + b"".join(struct.pack("<IIIII", *field) for field in fields)


def speech_definition() -> bytes:
    fields = [(ACTUAL_WORDING_ID, 7, 1, 0, 4)]
    for index, field_id in enumerate(LANGUAGE_FIELD_IDS):
        fields.append((field_id, 0x1007, 1, 8 + index * 16, 16))
    return definition(SPEECH_DEF, 248198, "Speech", fields, ref=1)


def script_line_definition() -> bytes:
    return definition(
        SCRIPT_LINE_DEF,
        248198,
        "ScriptLine",
        [(0xF1925D87, 6, 1, 0, 16), (0x59654D81, 0x1008, 1, 16, 16)],
    )


def instance_fixture() -> bytes:
    data = bytearray(0x130)
    # Root object header and its two fields.
    struct.pack_into("<Q", data, 0x10, 0x30)
    struct.pack_into("<I", data, 0x18, SCRIPT_LINE_DEF)
    struct.pack_into("<I", data, 0x1C, 123)
    struct.pack_into("<Q", data, 0x40, 0x50)  # Speech list offset
    struct.pack_into("<I", data, 0x48, 1)  # one Speech
    struct.pack_into("<I", data, 0x4C, 8)  # 64-bit object offsets
    struct.pack_into("<Q", data, 0x50, 0x70)
    # Speech object header and data.
    struct.pack_into("<Q", data, 0x70 + 0x10, 0x90)
    struct.pack_into("<I", data, 0x70 + 0x18, SPEECH_DEF)
    struct.pack_into("<I", data, 0x70 + 0x1C, 0)
    struct.pack_into("<I", data, 0x90, 732584)
    # de has two recordings; en_US has one; the other lists are empty.
    struct.pack_into("<Q", data, 0x98, 0x120)
    struct.pack_into("<I", data, 0xA0, 2)
    struct.pack_into("<I", data, 0xA4, 4)
    struct.pack_into("<Q", data, 0xA8, 0x128)
    struct.pack_into("<I", data, 0xB0, 1)
    struct.pack_into("<I", data, 0xB4, 4)
    for offset in (0xB8, 0xC8, 0xD8, 0xE8, 0xF8):
        struct.pack_into("<I", data, offset + 8, 0)
        struct.pack_into("<I", data, offset + 12, 4)
    struct.pack_into("<II", data, 0x120, 111, 112)
    struct.pack_into("<I", data, 0x128, 921583)
    return bytes(data)


def language_fixture() -> bytes:
    data = bytearray(200)
    struct.pack_into("<IIQQ", data, 0, 1, 2, 24, 40)
    struct.pack_into("<II", data, 24, 732584, 999)
    struct.pack_into("<QII", data, 40, 80, 6, 0)
    struct.pack_into("<QII", data, 56, 120, 4, 0)
    data[80:80 + 12] = "hello\x00".encode("utf-16-le")
    data[120:120 + 8] = "bye\x00".encode("utf-16-le")
    return bytes(data)


class HprGenesysTests(unittest.TestCase):
    def make_tree(self, root: Path) -> None:
        definitions = root / "GAMEPLAY" / "GenesysDefinition"
        instances = root / "GAMEPLAY" / "GenesysInstance"
        definitions.mkdir(parents=True)
        instances.mkdir(parents=True)
        (definitions / "script.dat").write_bytes(script_line_definition())
        (definitions / "speech.dat").write_bytes(speech_definition())
        (instances / "line.dat").write_bytes(instance_fixture())
        # An unrelated root is skipped without requiring its schema.
        other = root / "OTHER" / "GenesysInstance"
        other.mkdir(parents=True)
        (other / "other.dat").write_bytes(b"\0" * 0x20)

    def test_extracts_provenance_empty_lists_and_multiple_audio_ids(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.make_tree(root)
            inventory = extract_speech_records(root)
        self.assertEqual(inventory["counts"]["instance_files"], 2)
        self.assertEqual(inventory["counts"]["script_line_files"], 1)
        self.assertEqual(inventory["counts"]["speech_objects"], 1)
        self.assertEqual(inventory["counts"]["unique_nonzero_wording_ids"], 1)
        self.assertEqual(inventory["counts"]["unique_nonzero_english_audio_ids"], 1)
        record = inventory["records"][0]
        self.assertEqual(record["script_line_id"], 123)
        self.assertEqual(record["wording_id"], 732584)
        self.assertEqual(record["audio"]["de"], [111, 112])
        self.assertEqual(record["audio"]["en_US"], [921583])
        self.assertEqual(record["audio"]["es"], [])

    def test_language_dat_reader_and_source_text(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "language.dat"
            path.write_bytes(language_fixture())
            language = read_language_file(path)
        self.assertEqual(language, {732584: "hello", 999: "bye"})
        inventory = {"counts": {}, "records": [{"wording_id": 732584}, {"wording_id": 123456}, {"wording_id": 0}]}
        with_text = add_source_text(inventory, language)
        self.assertEqual([row["source_text"] for row in with_text["records"]], ["hello", None, None])
        self.assertEqual(with_text["counts"]["wording_ids_missing_from_language"], 1)

    def test_ambiguous_target_schema_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self.make_tree(root)
            other = root / "ROADDATA" / "GenesysDefinition"
            other.mkdir(parents=True)
            # Change the schema while retaining a valid definition header.
            changed_definition = definition(
                SCRIPT_LINE_DEF,
                248198,
                "ScriptLine",
                [(0xF1925D87, 6, 1, 0, 16), (0x59654D81, 0x1008, 1, 16, 16), (1, 0, 1, 32, 4)],
            )
            (other / "script.dat").write_bytes(changed_definition)
            with self.assertRaises(HprGenesysError):
                extract_speech_records(root)


if __name__ == "__main__":
    unittest.main()
