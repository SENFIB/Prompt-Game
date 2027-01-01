#!/usr/bin/env python3
"""Small, dependency-free reader/writer for Days Gone legacy locres files.

The game uses the legacy (version 0) layout documented in DaysGoneToolkit:
uint32 namespace count, then FString namespace, uint32 key count, and for
 each key an FString key, uint32 source hash, and FString value.
"""
from __future__ import annotations

import struct
from pathlib import Path
from typing import Any, Iterable


class LocresFormatError(ValueError):
    pass


def read_fstring(data: bytes, offset: int) -> tuple[str, bool | None, int]:
    if offset + 4 > len(data):
        raise LocresFormatError(f"truncated FString length at {offset}")
    length = struct.unpack_from("<i", data, offset)[0]
    offset += 4
    if length == 0:
        return "", None, offset
    if length < 0:
        chars = -length
        byte_count = chars * 2
        if byte_count > len(data) - offset:
            raise LocresFormatError(f"truncated wide FString at {offset}")
        raw = data[offset : offset + byte_count]
        try:
            text = raw.decode("utf-16le").rstrip("\x00")
        except UnicodeDecodeError as exc:
            raise LocresFormatError(f"invalid wide FString at {offset}: {exc}") from exc
        return text, True, offset + byte_count
    byte_count = length
    if byte_count > len(data) - offset:
        raise LocresFormatError(f"truncated narrow FString at {offset}")
    raw = data[offset : offset + byte_count]
    try:
        text = raw.decode("utf-8").rstrip("\x00")
    except UnicodeDecodeError as exc:
        raise LocresFormatError(f"invalid UTF-8 FString at {offset}: {exc}") from exc
    return text, False, offset + byte_count


def write_fstring(text: str, wide: bool | None = False) -> bytes:
    if text == "":
        return struct.pack("<i", 0)
    if wide:
        raw = text.encode("utf-16le") + b"\x00\x00"
        return struct.pack("<i", -(len(raw) // 2)) + raw
    raw = text.encode("utf-8") + b"\x00"
    return struct.pack("<i", len(raw)) + raw


def read_u32(data: bytes, offset: int) -> tuple[int, int]:
    if offset + 4 > len(data):
        raise LocresFormatError(f"truncated uint32 at {offset}")
    return struct.unpack_from("<I", data, offset)[0], offset + 4


def parse_locres(data: bytes) -> list[dict[str, Any]]:
    offset = 0
    namespace_count, offset = read_u32(data, offset)
    # A corrupt count must not cause an unbounded loop.
    if namespace_count > 1000000:
        raise LocresFormatError(f"implausible namespace count: {namespace_count}")
    namespaces = []
    for _ in range(namespace_count):
        name, name_wide, offset = read_fstring(data, offset)
        key_count, offset = read_u32(data, offset)
        if key_count > 100000000:
            raise LocresFormatError(f"implausible key count: {key_count}")
        items = []
        for _ in range(key_count):
            key, key_wide, offset = read_fstring(data, offset)
            source_hash, offset = read_u32(data, offset)
            value, value_wide, offset = read_fstring(data, offset)
            items.append(
                {
                    "key": key,
                    "key_wide": key_wide,
                    "hash": source_hash,
                    "value": value,
                    "value_wide": value_wide,
                }
            )
        namespaces.append({"name": name, "name_wide": name_wide, "items": items})
    if offset != len(data):
        raise LocresFormatError(f"locres has {len(data) - offset} trailing bytes")
    return namespaces


def dump_locres(namespaces: Iterable[dict[str, Any]]) -> bytes:
    namespaces = list(namespaces)
    out = bytearray(struct.pack("<I", len(namespaces)))
    for namespace in namespaces:
        out += write_fstring(namespace["name"], namespace.get("name_wide"))
        items = namespace["items"]
        out += struct.pack("<I", len(items))
        for item in items:
            out += write_fstring(item["key"], item.get("key_wide"))
            out += struct.pack("<I", int(item["hash"]) & 0xFFFFFFFF)
            out += write_fstring(item["value"], item.get("value_wide"))
    return bytes(out)


def load_locres(path: str | Path) -> list[dict[str, Any]]:
    return parse_locres(Path(path).read_bytes())


def save_locres(path: str | Path, namespaces: Iterable[dict[str, Any]]) -> None:
    Path(path).write_bytes(dump_locres(namespaces))


def namespaces_from_json(data: Any) -> list[dict[str, Any]]:
    if not isinstance(data, list):
        raise ValueError("locres JSON must be a list of namespaces")
    # Validate the shape before any output is written.
    for namespace in data:
        if not isinstance(namespace, dict) or not isinstance(namespace.get("items"), list):
            raise ValueError("each namespace must contain an items list")
        for item in namespace["items"]:
            for field in ("key", "hash", "value"):
                if field not in item:
                    raise ValueError(f"locres item is missing {field}")
    return data
