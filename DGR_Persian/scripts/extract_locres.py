#!/usr/bin/env python3
"""Extract a Days Gone ``Everything.locres`` that was dumped from the main PAK.

The file extracted from ``BendGame-WindowsNoEditor.pak`` is NOT a plain locres.
It is a raw UE pak record (FPakEntry header + compression block table) followed by
Oodle/Kraken-compressed blocks, so the legacy locres parser cannot read it.

Layout (verified on ``MainPak_Fixed/.../en/Everything.locres``):
    u64 offset (0), u64 compressed size, u64 uncompressed size,
    u32 method (4 = Oodle), 20-byte SHA1, u32 block count,
    block_count x (u64 start, u64 end)   -- absolute pak offsets
    u8 flags, u32 compression block size (65536)
    then compressed blocks back to back, starting at byte 601 for this file.

Block decoding needs an Oodle/Kraken decoder.  This script calls one external
command-line decoder (``--decoder``) that takes ``<in> <offset> <rawsize> <out>``
and prints ``ret=<n>``.  Build one from the open-source ``ooz`` project
(https://github.com/powzix/ooz, Kraken only, Linux build needs a small shim for
the Windows-only headers).  Without a decoder the script fails loudly.

Usage:
    python scripts/extract_locres.py --input Everything.locres \
        --decoder /path/to/ooztest --output Everything.en.locres.decoded
"""
from __future__ import annotations

import argparse
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

METHOD_OODLE = 4
BLOCK_SIZE = 65536


def decode_record(data: bytes, decoder: Path) -> bytes:
    comp_size, raw_size = struct.unpack_from("<QQ", data, 8)
    method = struct.unpack_from("<I", data, 24)[0]
    if method != METHOD_OODLE:
        raise ValueError(f"unsupported compression method {method} (expected Oodle=4)")
    block_count = struct.unpack_from("<I", data, 48)[0]
    blocks = [struct.unpack_from("<QQ", data, 52 + 16 * i) for i in range(block_count)]
    pos = 52 + 16 * block_count + 5  # flags (u8) + block size (u32)
    if sum(end - start for start, end in blocks) != comp_size:
        raise ValueError("block table does not match the compressed size")

    out = bytearray()
    with tempfile.TemporaryDirectory() as tmp:
        for index, (start, end) in enumerate(blocks):
            size = end - start
            chunk_path = Path(tmp) / f"block{index}.bin"
            out_path = Path(tmp) / f"out{index}.bin"
            chunk_path.write_bytes(data[pos : pos + size])
            pos += size
            expect = min(BLOCK_SIZE, raw_size - len(out))
            proc = subprocess.run(
                [str(decoder), str(chunk_path), "0", str(expect), str(out_path)],
                capture_output=True, text=True,
            )
            if not proc.stdout.startswith("ret=") or proc.stdout.strip() == "ret=-1":
                raise RuntimeError(f"block {index} failed: {proc.stdout!r} {proc.stderr!r}")
            out += out_path.read_bytes()
    if len(out) != raw_size:
        raise RuntimeError(f"decoded {len(out)} bytes, expected {raw_size}")
    return bytes(out)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--decoder", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    from persian_dubbing.locres import parse_locres

    raw = decode_record(args.input.read_bytes(), args.decoder)
    namespaces = parse_locres(raw)
    args.output.write_bytes(raw)
    items = sum(len(ns.get("items", [])) for ns in namespaces)
    print(f"decoded {len(raw)} bytes, {len(namespaces)} namespace(s), {items} entries -> {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
