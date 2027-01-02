# -*- coding: utf-8 -*-
"""Build Persian en00 G1 (histogram) + G2 (binary) chunks.

Keeps entry hashes/order from original en00 G2; pool strings replaced with
Persian translations encoded via a NEW histogram byte->char table (G1 slots).
Format (NFSToolHB/Frostbite): all offset fields store (actual-8).
  G2 header: magic 0x39000, size-8, count, dataOffsetField=140, stringsOffsetField,
             section 'Default\\0', zeros to 148; entries (hash, offset) x count at 148;
             pool at stringsOffsetField+8.
  G1 header: magic 0x39001, size-8, 256, 256 zeros, 128 x u16 byte->char slots @268,
             then preserved tail.
"""
import struct, json, collections

BASE = "work/fc27_loc/en00_v2"
g1_orig = open("work/fc27_stage3c_incoming/decompressed/001__en__en_db_g1_52eb96b8.bin", "rb").read()
entries = json.load(open(BASE + "/en00_entries_v2.json", encoding="utf-8"))
uniq = json.load(open(BASE + "/en00_unique_v2.json", encoding="utf-8"))
FA = json.load(open(BASE + "/fa_final.json", encoding="utf-8"))
assert len(uniq) == len(FA) == 811
en2fa = dict(zip(uniq, FA))

# ---- char -> byte allocation -------------------------------------------------
# slot i <-> byte DefArray[i]; DefArray = [0x02, 0x81..0xFF]
DEFARRAY = [0x02] + list(range(0x81, 0x100))
BYTE2SLOT = {b: i for i, b in enumerate(DEFARRAY)}
# preserved mappings
char2byte = {
    "\u2019": 0x81,  # ’
    "\u2026": 0x82,  # …
}
# Persian chars in fixed allocation order
fa_chars = [
    "\u06cc",  # ی
    "\u0627",  # ا
    "\u0648",  # و
    "\u0631",  # ر
    "\u0646",  # ن
    "\u0647",  # ه
    "\u0645",  # م
    "\u0628",  # ب
    "\u062f",  # د
    "\u062a",  # ت
    "\u200c",  # ZWNJ
    "\u06a9",  # ک
    "\u0644",  # ل
    "\u0633",  # س
    "\u0632",  # ز
    "\u0634",  # ش
    "\u060c",  # ،
    "\u0641",  # ف
    "\u06af",  # گ
    "\u062e",  # خ
    "\u0642",  # ق
    "\u062c",  # ج
    "\u0639",  # ع
    "\u067e",  # پ
    "\u0686",  # چ
    "\u062d",  # ح
    "\u061f",  # ؟
    "\u0637",  # ط
    "\u0622",  # آ
    "\u0635",  # ص
    "\u0630",  # ذ
    "\u062b",  # ث
    "\u0638",  # ظ
    "\u0626",  # ئ
    "\u0636",  # ض
    "\u0624",  # ؤ
    "\u0698",  # ژ
    "\u063a",  # غ
    "\u00ab",  # «
    "\u00bb",  # »
    "\u0623",  # أ
    "\u066a",  # ٪
]
next_byte = 0x83
for ch in fa_chars:
    char2byte[ch] = next_byte
    next_byte += 1
print(f"allocated {len(fa_chars)} chars, bytes 0x83..0x{next_byte-1:02x}")

def encode(text):
    out = bytearray()
    for ch in text:
        o = ord(ch)
        if o < 0x80:
            out.append(o)
        else:
            b = char2byte.get(ch)
            assert b is not None, f"unmapped char U+{o:04X} {ch!r}"
            out.append(b)
    return bytes(out)

# ---- build new G1 ------------------------------------------------------------
g1 = bytearray(g1_orig)
sec_off = 268
for ch, b in char2byte.items():
    slot = BYTE2SLOT[b]
    struct.pack_into("<H", g1, sec_off + slot * 2, ord(ch))
# slot0 (byte 0x02) left as original (2); slots 64/105/116 keep À/é/ô (unused bytes)
open(BASE + "/G1_fa_histogram.bin", "wb").write(g1)
print("G1_fa size:", len(g1))

# ---- build new G2 ------------------------------------------------------------
# pool order: unique strings by min original offset
first_off = {}
for e in entries:
    t = e["text"]
    if t not in first_off or e["offset"] < first_off[t]:
        first_off[t] = e["offset"]
pool_order = sorted(first_off, key=lambda t: first_off[t])
pool = bytearray()
new_off = {}
for t in pool_order:
    new_off[t] = len(pool)
    pool += encode(en2fa[t]) + b"\x00"
count = len(entries)
tab_field = 140
tab_start = tab_field + 8
str_start = tab_start + count * 8
str_field = str_start - 8
total = str_start + len(pool)
hdr = struct.pack("<IIIII", 0x39000, total - 8, count, tab_field, str_field)
section = b"Default\x00"
pad = tab_start - (len(hdr) + len(section))
assert pad >= 0
g2 = bytearray(hdr + section + b"\x00" * pad)
assert len(g2) == tab_start, len(g2)
for e in entries:
    g2 += struct.pack("<II", e["hash"], new_off[e["text"]])
assert len(g2) == str_start, (len(g2), str_start)
g2 += pool
assert len(g2) == total
open(BASE + "/G2_fa_binary.bin", "wb").write(g2)
print(f"G2_fa size: {len(g2)} (orig 59691), pool: {len(pool)}, stringsOffsetField: {str_field}")

# ---- verify round-trip with NFS decode logic --------------------------------
sec = struct.unpack_from("<128H", bytes(g1), sec_off)
def decode(bs):
    out = []
    for b in bs:
        if b == 0x0A:
            out.append("\n"); continue
        slot = BYTE2SLOT.get(b)
        if slot is not None and sec[slot]:
            out.append(chr(sec[slot]))
        else:
            out.append(chr(b))
    return "".join(out)
fsize, n, tf, sf = struct.unpack_from("<iIII", bytes(g2), 4)
assert (n, tf, sf) == (count, tab_field, str_field)
pool2 = bytes(g2)[sf + 8:]
bad = 0
for i, e in enumerate(entries):
    h, off = struct.unpack_from("<II", bytes(g2), tf + 8 + i * 8)
    assert h == e["hash"], (i, h, e["hash"])
    end = pool2.find(b"\x00", off)
    txt = decode(pool2[off:end])
    if txt != en2fa[e["text"]]:
        bad += 1
        if bad <= 3:
            print("MISMATCH", i, repr(txt), "!=", repr(en2fa[e["text"]]))
print("round-trip mismatches:", bad)
# dump mapping table
mp = {f"U+{ord(c):04X}": f"0x{b:02X}" for c, b in sorted(char2byte.items(), key=lambda kv: kv[1])}
json.dump(mp, open(BASE + "/char_byte_map.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("saved char_byte_map.json")
