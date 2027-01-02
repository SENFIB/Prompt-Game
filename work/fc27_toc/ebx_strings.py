#!/usr/bin/env python3
"""Minimal RIFF-EBX (EBXD/EFIX/EBXX) front-end parser for FC27 assets.

Port of the document-layout parts of Kalmarv/frostbite-formats `ebx/decode.rs`
(read_chunks + read_fixup + EBXX counts), GPL-3.0-or-later upstream; this
front-end only extracts layout facts FC27 files embed (FC27 has no REFL/RFL2
chunk, so full typed decode is not possible without the game type registry):

- file GUID (EFIX first 16 bytes)
- type GUIDs + signatures, instance data offsets
- imports (file_guid, class_guid) pairs
- pointer/resource/import/type-info relocation offsets
- arrays/boxed/strings section offsets (data-relative into EBXD)
- every string in the EBXD string section (NUL-separated)

Usage: ebx_strings.py <file.ebx|.bin> [...]  -> JSON to stdout
       ebx_strings.py --dir <decompressed_dir> --out corpus.json
"""
import json
import struct
import sys


def align_up(v, a):
    return ((v + a - 1) // a) * a if a > 1 else v


class Cur:
    def __init__(self, d):
        self.d = d
        self.p = 0

    def u32(self):
        v = struct.unpack_from("<I", self.d, self.p)[0]
        self.p += 4
        return v

    def i32(self):
        v = struct.unpack_from("<i", self.d, self.p)[0]
        self.p += 4
        return v

    def take(self, n):
        v = self.d[self.p:self.p + n]
        self.p += n
        return v

    def arr16(self):
        return self.take(16).hex()


def read_chunks(d):
    if d[:4] != b"RIFF":
        raise ValueError("not RIFF")
    riff_end = struct.unpack_from("<I", d, 4)[0] + 8
    form = d[8:12]
    if form not in (b"EBX\x00", b"EBXS"):
        raise ValueError(f"bad form {form!r}")
    chunks = {}
    off = 12
    while off + 8 <= riff_end and off + 8 <= len(d):
        cid = d[off:off + 4]
        size = struct.unpack_from("<I", d, off + 4)[0]
        begin = off + 8
        chunks[cid.decode("latin1")] = (begin, begin + size)
        off = begin + size + (size & 1)
    return chunks, riff_end


def parse_ebx(path):
    d = open(path, "rb").read()
    chunks, _ = read_chunks(d)
    if "EBXD" not in chunks or "EFIX" not in chunks:
        raise ValueError("missing EBXD/EFIX")
    dbeg, dend = chunks["EBXD"]
    data_start = align_up(dbeg, 16)
    payload = d[data_start:dend]

    r = Cur(d)
    r.p = chunks["EFIX"][0]
    eend = chunks["EFIX"][1]
    file_guid = r.arr16()
    ntypes = r.i32()
    type_guids = [r.arr16() for _ in range(ntypes)]
    nsigs = r.i32()
    sigs = [r.u32() for _ in range(nsigs)]
    exported = r.i32()
    ninst = r.i32()
    inst_offsets = [r.u32() for _ in range(ninst)]

    def offsets():
        n = r.i32()
        return [r.u32() for _ in range(n)]

    ptr_offs = offsets()
    res_offs = offsets()
    nimp = r.i32()
    imports = []
    for _ in range(nimp):
        fg = r.arr16()
        cg = r.arr16()
        imports.append({"file_guid": fg, "class_guid": cg})
    imp_offs = offsets()
    tinfo_offs = offsets()
    arrays_off = r.u32()
    boxed_off = r.u32()
    strings_off = r.u32()
    boxed_refs = []
    if r.p < eend:
        boxed_refs = offsets()

    # EBXX counts
    ebxx = {"arrays": 0, "boxed": 0}
    if "EBXX" in chunks:
        xr = Cur(d)
        xr.p = chunks["EBXX"][0]
        ebxx = {"arrays": xr.i32(), "boxed": xr.i32()}

    # strings in string section: strings_off .. end of EBXD data
    strings = []
    if 0 <= strings_off <= len(payload):
        raw = payload[strings_off:]
        for part in raw.split(b"\x00"):
            if not part:
                continue
            try:
                strings.append(part.decode("utf-8"))
            except UnicodeDecodeError:
                strings.append(part.decode("utf-8", "replace"))

    return {
        "file_guid": file_guid,
        "type_guids": type_guids,
        "type_signatures": [f"{s:#010x}" for s in sigs],
        "exported_instances": exported,
        "instance_offsets": inst_offsets,
        "pointer_offsets": ptr_offs,
        "resource_ref_offsets": res_offs,
        "imports": imports,
        "import_offsets": imp_offs,
        "type_info_offsets": tinfo_offs,
        "arrays_offset": arrays_off,
        "boxed_values_offset": boxed_off,
        "strings_offset": strings_off,
        "boxed_reference_offsets": boxed_refs,
        "ebxx": ebxx,
        "data_start_fileoff": data_start,
        "ebxd_len": dend - dbeg,
        "strings": strings,
    }


def main():
    args = sys.argv[1:]
    out = {}
    for a in args:
        try:
            out[a] = parse_ebx(a)
        except Exception as e:  # noqa: BLE001
            out[a] = {"error": str(e)}
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
