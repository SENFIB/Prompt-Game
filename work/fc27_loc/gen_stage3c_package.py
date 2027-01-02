#!/usr/bin/env python3
"""Generate Stage-3c extractor package: English loc DB (2 chunks).

Source of truth: Data\Win32\superbundlelayout\installpackage_00\en\loc\en.toc
(parsed here from the user-uploaded FC27_All_TOCs.zip extraction):
  chunk 0: GUID == en stub GUID1 (52eb96b8...), offset 0,    size 371
  chunk 1: GUID == en stub GUID2 (552876ba...), offset 371,  size 21433
  both: persistent chunk 2268921989 (0x873d0085), archive 1
Uses the verified Stage-1 template with a custom slice table.
"""
import csv
import json
import os
import zipfile

ROOT = "/home/user/Game-Mod"
TPL = os.path.join(ROOT, "work/fc27_toc/Extract_FC27_74_Slices.template.ps1")
DIST = os.path.join(ROOT, "work/fc27_loc/stage3c_package")
os.makedirs(DIST, exist_ok=True)

EN_TOC = os.path.join(
    ROOT,
    "work/fc27_tocs_incoming/extracted",
    "superbundlelayout\\installpackage_00\\en\\loc\\en.toc")
SG = json.load(open(os.path.join(
    ROOT, "work/fc27_stage3b_incoming/stub_guids_v2.json")))

_src = open(os.path.join(ROOT, "work/fc27_toc/parse_fc27_toc.py"),
            encoding="utf-8").read()
_ns = {}
exec(_src[:_src.index("\nfiles=[")], _ns)
t = _ns["parse_toc"](EN_TOC)
chunks = t["chunks"]
assert len(chunks) == 2, chunks
by_guid = {c["guid"]: c for c in chunks}
assert SG["en_G1"] in by_guid and SG["en_G2"] in by_guid, by_guid.keys()

CHDEC = 2268921989
slices = []
for tag, gkey in (("g1", "en_G1"), ("g2", "en_G2")):
    c = by_guid[SG[gkey]]
    assert c["loc"]["chunk"] == CHDEC and c["loc"]["archive"] == 1, c
    slices.append({
        # NOTE: Toc is only a label + part of the output filename.
        # Keep it FLAT (no slashes): the template turns "/" into "\"
        # path separators in the output filename, which fails on write.
        "Toc": "en.toc",
        "Bundle": "loc/en_db_%s_%s" % (tag, SG[gkey][:8]),
        "ChunkHex": "0x%08x" % CHDEC, "ChunkDec": CHDEC,
        "Archive": c["loc"]["archive"], "Offset": c["offset"],
        "Size": c["size"],
        "ExpectedDir": "superbundlelayout/installpackage_00/en"})
print("slices:", json.dumps(slices, indent=1))
N = len(slices)

tpl = open(TPL, encoding="utf-8").read()
M1, M2 = N + 1, N + 2
REPL = [
    ("FC27_74_Manifest_Slices.zip", "FC27_Stage3c_LocDB_en.zip"),
    ("FC27_Slices_Output", "FC27_Stage3c_Output"),
    ("Extracts exactly 74 bundle-manifest slices",
     f"Extracts exactly {N} assets"),
    ("(74/74 verified)", f"({N}/{N} verified)"),
    ("-ne 74", f"-ne {N}"),
    ("exactly 74 entries", f"exactly {N} entries"),
    ("(74 slices)", f"({N} assets)"),
    ("all 74 slices fit", f"all {N} assets fit"),
    ("Extracting 74 slices", f"Extracting {N} assets"),
    ("{0:D3}/74", "{0:D3}/" + str(N)),
    ("-lt 76", f"-lt {M2}"),
    ("at least 76 (74 slices + 2 reports)",
     f"at least {M2} ({N} assets + 2 reports)"),
    ("DONE: 74/74", f"DONE: {N}/{N}"),
    ("74 manifest slices extraction report",
     f"{N} assets extraction report"),
]
for a, b in REPL:
    assert a in tpl, a
    tpl = tpl.replace(a, b)
assert "__SLICES_JSON__" in tpl
tpl = tpl.replace("__SLICES_JSON__",
                  json.dumps(slices, indent=1, ensure_ascii=False))
ps_path = os.path.join(DIST, "Extract_FC27_Stage3c_LocDB_en.ps1")
open(ps_path, "w", encoding="utf-8-sig", newline="\r\n").write(tpl)
print("wrote", ps_path)

bat = ("@echo off\r\nsetlocal\r\ncd /d \"%~dp0\"\r\n"
       "powershell.exe -NoProfile -ExecutionPolicy Bypass -File "
       "\"%~dp0Extract_FC27_Stage3c_LocDB_en.ps1\" %*\r\n"
       "set EXITCODE=%ERRORLEVEL%\r\necho.\r\n"
       "if \"%EXITCODE%\"==\"0\" (\r\n"
       "  echo SUCCESS. Upload FC27_Stage3c_Output\\FC27_Stage3c_LocDB_en.zip\r\n"
       ") else (\r\n"
       "  echo FAILED with code %EXITCODE%. See FC27_Stage3c_Output\\extraction_report.txt\r\n"
       ")\r\npause\r\nexit /b %EXITCODE%\r\n")
open(os.path.join(DIST, "RUN_EXTRACT_STAGE3C.bat"), "w",
     encoding="utf-8", newline="").write(bat)

with open(os.path.join(DIST, "stage3c_table.csv"), "w", newline="",
          encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=["index", "guid", "chunk_dec", "archive",
                                      "offset", "stored_size"])
    w.writeheader()
    for i, s in enumerate(slices, 1):
        w.writerow({"index": i, "guid": SG["en_G%d" % i],
                    "chunk_dec": s["ChunkDec"], "archive": s["Archive"],
                    "offset": s["Offset"], "stored_size": s["Size"]})

readme = """راهنمای استخراج مرحلهٔ 3c‏ FC 27 (دیتابیس متن انگلیسی بازی - فقط 2 فایل)

این پکیج 2 تکهٔ دیتابیس متن انگلیسی بازی را از فایل‌های بازی بیرون می‌کشد:
- GUID1 (371 بایت) و GUID2 (21,433 بایت) از سوپرباندل installpackage_00/en
هیچ فایلی از بازی تغییر نمی‌کند (فقط خوانده می‌شود).

روش کار:
1) همین پوشه را از ZIP دربیار.
2) روی RUN_EXTRACT_STAGE3C.bat دابل‌کلیک کن.
3) اگر پوشهٔ Data را پرسید، این مسیر را Paste کن و Enter بزن:
   C:\\Games\\EA Sports FC 27\\Data
4) صبر کن SUCCESS بنویسد.
5) فایل FC27_Stage3c_Output\\FC27_Stage3c_LocDB_en.zip را
   در Dropbox پوشهٔ Games/FC 27 آپلود کن و بگو: رسید

لینک دانلود همین پکیج در پیام چت است.
"""
open(os.path.join(DIST, "README_FA.txt"), "w", encoding="utf-8").write(readme)

zpath = os.path.join(DIST, "FC27_Stage3c_LocDB_Package.zip")
with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
    for n in ("Extract_FC27_Stage3c_LocDB_en.ps1",
              "RUN_EXTRACT_STAGE3C.bat", "README_FA.txt",
              "stage3c_table.csv"):
        z.write(os.path.join(DIST, n), n)
print("package zip:", zpath, os.path.getsize(zpath), "bytes")
