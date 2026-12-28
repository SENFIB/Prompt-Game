#!/usr/bin/env python3
"""Join Stage3 (984) manifests with globals/globalsfull TOC region tables.

Streaming version of decode_manifests.py (no chunkMeta parse): writes
work/fc27_stage3_incoming/decoded/bundle_assets_984.csv with archive
offsets for every asset in globals.toc + globalsfull.toc bundles.
"""
import csv
import json
import os
import sys
import time

ROOT = "/home/user/Game-Mod"
SLICES_DIR = os.path.join(ROOT, "work/fc27_stage3_incoming/extracted/slices")
SLICES_TABLE = os.path.join(ROOT, "work/fc27_loc/stage3_package/stage3_table.csv")
TOC_DIR = os.path.join(ROOT, "dropbox")
OUT_DIR = os.path.join(ROOT, "work/fc27_stage3_incoming/decoded")
OUT_CSV = os.path.join(OUT_DIR, "bundle_assets_984.csv")
os.makedirs(OUT_DIR, exist_ok=True)

_src = open(os.path.join(ROOT, "work/fc27_toc/parse_fc27_toc.py"),
            encoding="utf-8").read()
_ns = {}
exec(_src[:_src.index("\nfiles=[")], _ns)
parse_toc = _ns["parse_toc"]
parse_manifest = _ns["parse_manifest"]

with open(SLICES_TABLE, encoding="utf-8") as f:
    table = {r["output_filename"]: r for r in csv.DictReader(f)}
assert len(table) == 984, len(table)

toc_bundles = {}
t0 = time.time()
for fn in ["globals.toc", "globalsfull.toc"]:
    toc = parse_toc(os.path.join(TOC_DIR, fn))
    for b in toc["bundles"]:
        toc_bundles[(fn, b["name"])] = b
    print(fn, "bundles:", len(toc["bundles"]), "chunks:", len(toc["chunks"]),
          f"({time.time()-t0:.1f}s)", flush=True)

FIELDS = ["slice_index", "toc", "bundle", "kind", "index_in_kind",
          "region_file_index", "name_or_guid", "sha1", "size", "rtype",
          "rmeta", "rid", "file_patch", "file_chunk", "file_archive",
          "file_offset", "file_stored_size", "slice_filename"]

problems = []
n_assets = 0
fnames = sorted(os.listdir(SLICES_DIR))
with open(OUT_CSV, "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=FIELDS)
    w.writeheader()
    for n, fname in enumerate(fnames, 1):
        trow = table[fname]
        toc_file, bundle_name = trow["toc"], trow["bundle"]
        b = toc_bundles.get((toc_file, bundle_name))
        if b is None:
            problems.append(f"{fname}: bundle not in TOC")
            continue
        files = b["files"]
        man = parse_manifest(open(os.path.join(SLICES_DIR, fname), "rb").read())
        if len(files) != man["total"] + 1:
            problems.append(f"{fname}: files {len(files)} != total+1 {man['total']+1}")
        seq = []
        for i, a in enumerate(man["ebx"]):
            seq.append(("ebx", i, 1 + i, a["name"], a["sha1"], a["size"], "", "", ""))
        for i, a in enumerate(man["res"]):
            seq.append(("res", i, 1 + man["ne"] + i, a["name"], a["sha1"],
                        a["size"], hex(a["rtype"]), a["rmeta"], str(a["rid"])))
        for i, a in enumerate(man["chunks"]):
            seq.append(("chunk", i, 1 + man["ne"] + man["nr"] + i, a["guid"],
                        a["sha1"], a["lsize"], "", "", ""))
        for kind, idx, fidx, name, sha1, size, rtype, rmeta, rid in seq:
            fl = files[fidx] if fidx < len(files) else None
            w.writerow({
                "slice_index": int(trow["index"]), "toc": toc_file,
                "bundle": bundle_name, "kind": kind, "index_in_kind": idx,
                "region_file_index": fidx, "name_or_guid": name, "sha1": sha1,
                "size": size, "rtype": rtype, "rmeta": rmeta, "rid": rid,
                "file_patch": fl["loc"]["patch"] if fl else "",
                "file_chunk": fl["loc"]["chunk"] if fl else "",
                "file_archive": fl["loc"]["archive"] if fl else "",
                "file_offset": fl["offset"] if fl else "",
                "file_stored_size": fl["size"] if fl else "",
                "slice_filename": fname,
            })
            n_assets += 1
        if n % 100 == 0:
            print(f"{n}/984 bundles, {n_assets} assets, {time.time()-t0:.1f}s",
                  flush=True)

print(f"DONE assets={n_assets} problems={len(problems)} elapsed={time.time()-t0:.1f}s")
for p in problems[:20]:
    print("PROBLEM:", p)
json.dump({"assets": n_assets, "problems": problems},
          open(os.path.join(OUT_DIR, "join_run.json"), "w"), indent=1)
