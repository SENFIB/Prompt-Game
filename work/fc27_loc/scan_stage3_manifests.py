#!/usr/bin/env python3
"""Scan Stage3 (984) bundle manifests for the UI text DB asset.

Targets (from the English FsUITextDatabase stub instance):
  GUID1 52eb96b8d0657a02bba4716a070d4bcd, GUID2 552876ba364f9e8b6f9934488e3ed58d
  sizes 271376 / 59691.
Searches chunk GUIDs (all byte-order variants), EBX/RES names and sizes.
Output: work/fc27_stage3_incoming/scan_hits.json + stdout summary.
"""
import json
import os
import re
import sys

ROOT = "/home/user/Game-Mod"
SLICES = os.path.join(ROOT, "work/fc27_stage3_incoming/extracted/slices")
OUT = os.path.join(ROOT, "work/fc27_stage3_incoming/scan_hits.json")

_src = open(os.path.join(ROOT, "work/fc27_toc/parse_fc27_toc.py"),
            encoding="utf-8").read()
_ns = {}
exec(_src[:_src.index("\nfiles=[")], _ns)
parse_manifest = _ns["parse_manifest"]

GUIDS = ["52eb96b8d0657a02bba4716a070d4bcd", "552876ba364f9e8b6f9934488e3ed58d",
         "75162e93ee414103019dee359043e8bf", "bd73f616ba45224fb2e0c48b72b002f5"]


def variants(h):
    b = bytes.fromhex(h)
    return {
        "raw": h,
        "wordswap": b"".join(b[i:i + 4][::-1] for i in range(0, 16, 4)).hex(),
        "fullrev": b[::-1].hex(),
        "u16swap": b"".join(b[i:i + 2][::-1] for i in range(0, 16, 2)).hex(),
        "wordrev": b"".join(b[i:i + 4] for i in range(12, -1, -4)).hex(),
    }


TARGET = {}  # variant_hex -> (label, form)
for g in GUIDS:
    for form, v in variants(g).items():
        TARGET[v] = (g[:8], form)

NAME_RE = re.compile(r"uitext|textdatabase|localization|locdatabase|"
                     r"stringdatabase|textdb|/loc/|_loc_|langdb|"
                     r"database.*text|text.*database", re.I)

hits = []
stats = {"files": 0, "errors": 0, "chunks": 0, "ebx": 0, "res": 0}
for fname in sorted(os.listdir(SLICES)):
    data = open(os.path.join(SLICES, fname), "rb").read()
    stats["files"] += 1
    try:
        m = parse_manifest(data)
    except Exception as e:  # noqa: BLE001
        stats["errors"] += 1
        hits.append({"slice": fname, "error": repr(e)[:120]})
        continue
    stats["chunks"] += m["nc"]
    stats["ebx"] += m["ne"]
    stats["res"] += m["nr"]
    for c in m["chunks"]:
        if c["guid"] in TARGET:
            lab, form = TARGET[c["guid"]]
            hits.append({"slice": fname, "kind": "chunk", "guid_label": lab,
                         "guid_form": form, "guid": c["guid"],
                         "lsize": c["lsize"], "loff": c["loff"],
                         "sha1": c["sha1"]})
    for kind, arr in (("ebx", m["ebx"]), ("res", m["res"])):
        for a in arr:
            nm = a["name"] or ""
            if a["size"] in (271376, 59691) or NAME_RE.search(nm):
                hits.append({"slice": fname, "kind": kind, "name": nm[:160],
                             "size": a["size"], "sha1": a.get("sha1", "")[:16]})

print(stats)
print(f"hits: {len(hits)}")
for h in hits:
    if h.get("kind") == "chunk":
        print("CHUNK HIT", h)
print("--- name/size hits (first 60) ---")
shown = 0
for h in hits:
    if h.get("kind") in ("ebx", "res"):
        print(h)
        shown += 1
        if shown >= 60:
            break
json.dump({"stats": stats, "hits": hits}, open(OUT, "w"),
          ensure_ascii=False, indent=1)
print("wrote", OUT)
