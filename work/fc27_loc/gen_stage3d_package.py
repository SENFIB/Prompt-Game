#!/usr/bin/env python3
"""Generate Stage-3d extractor package: ALL English loc chunks from
installpackages 02/03/05/09 (the en_00 DB was Stage3c).

Slice table built by parsing the user-uploaded TOCs with parse_toc:
  superbundlelayout/installpackage_02/en/loc/en.toc  (23 chunks)
  superbundlelayout/installpackage_03/en/loc/en.toc  (105 chunks)
  superbundlelayout/installpackage_05/en/loc/en.toc  (12 chunks)
  superbundlelayout/installpackage_09/en/loc/en.toc  (1 chunk)
ExpectedDir resolved from layout persistentIndex -> directory.
Uses the verified Stage-1 template with a custom slice table.
"""
import csv
import json
import os
import zipfile

ROOT = "/home/user/Game-Mod"
TPL = os.path.join(ROOT, "work/fc27_toc/Extract_FC27_74_Slices.template.ps1")
DIST = os.path.join(ROOT, "work/fc27_loc/stage3d_package")
os.makedirs(DIST, exist_ok=True)
EXTRACTED = os.path.join(ROOT, "work/fc27_tocs_incoming/extracted")

_src = open(os.path.join(ROOT, "work/fc27_toc/parse_fc27_toc.py"),
            encoding="utf-8").read()
_ns = {}
exec(_src[:_src.index("\nfiles=[")], _ns)
parse_toc = _ns["parse_toc"]

layout = json.load(open(os.path.join(ROOT, "work/fc27_analysis/layout_parsed.json")))
dir_by_dec = {str(c["persistentIndex"]): c["directory"]
              for c in layout["installChunks"] if c["persistentIndex"] is not None}

PKGS = ["02", "03", "05", "09"]
slices, table = [], []
for pkg in PKGS:
    p = os.path.join(EXTRACTED,
                     f"superbundlelayout\\installpackage_{pkg}\\en\\loc\\en.toc")
    t = parse_toc(p)
    for c in t["chunks"]:
        chdec = c["loc"]["chunk"]
        s = {"Toc": f"en{pkg}.toc",
             "Bundle": f"loc/en{pkg}_{c['guid'][:8]}",
             "ChunkHex": "0x%08x" % chdec, "ChunkDec": chdec,
             "Archive": c["loc"]["archive"], "Offset": c["offset"],
             "Size": c["size"],
             "ExpectedDir": dir_by_dec[str(chdec)]}
        slices.append(s)
        table.append({"index": len(slices), "pkg": pkg, "guid": c["guid"],
                      "chunk_dec": chdec, "archive": s["Archive"],
                      "offset": s["Offset"], "stored_size": s["Size"]})

N = len(slices)
total = sum(s["Size"] for s in slices)
print(f"slices={N} total stored bytes={total} ({total/1048576:.1f} MiB)")
for pkg in PKGS:
    sub = [r for r in table if r["pkg"] == pkg]
    print(f"  installpackage_{pkg}: {len(sub)} chunks, "
          f"{sum(r['stored_size'] for r in sub)/1048576:.1f} MiB")

tpl = open(TPL, encoding="utf-8").read()
M1, M2 = N + 1, N + 2
REPL = [
    ("FC27_74_Manifest_Slices.zip", "FC27_Stage3d_LocDBs_en.zip"),
    ("FC27_Slices_Output", "FC27_Stage3d_Output"),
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
ps_path = os.path.join(DIST, "Extract_FC27_Stage3d_LocDBs_en.ps1")
open(ps_path, "w", encoding="utf-8-sig", newline="\r\n").write(tpl)
print("wrote", ps_path)

bat = ("@echo off\r\nsetlocal\r\ncd /d \"%~dp0\"\r\n"
       "powershell.exe -NoProfile -ExecutionPolicy Bypass -File "
       "\"%~dp0Extract_FC27_Stage3d_LocDBs_en.ps1\" %*\r\n"
       "set EXITCODE=%ERRORLEVEL%\r\necho.\r\n"
       "if \"%EXITCODE%\"==\"0\" (\r\n"
       "  echo SUCCESS. Upload FC27_Stage3d_Output\\FC27_Stage3d_LocDBs_en.zip\r\n"
       ") else (\r\n"
       "  echo FAILED with code %EXITCODE%. See FC27_Stage3d_Output\\extraction_report.txt\r\n"
       ")\r\npause\r\nexit /b %EXITCODE%\r\n")
open(os.path.join(DIST, "RUN_EXTRACT_STAGE3D.bat"), "w",
     encoding="utf-8", newline="").write(bat)

with open(os.path.join(DIST, "stage3d_table.csv"), "w", newline="",
          encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(table[0].keys()))
    w.writeheader()
    w.writerows(table)

readme = f"""راهنمای استخراج مرحلهٔ 3d‏ FC 27 (بقیهٔ دیتابیس‌های متن انگلیسی - {N} فایل)

این پکیج بقیهٔ تکه‌های دیتابیس متن انگلیسی بازی را از 4 سوپرباندل دیگر
(installpackage_02 و 03 و 05 و 09) بیرون می‌کشد. حجم خروجی حدود
{total/1048576:.0f} مگابایت است. هیچ فایلی از بازی تغییر نمی‌کند (فقط خوانده می‌شود).

روش کار:
1) همین پوشه را از ZIP دربیار.
2) روی RUN_EXTRACT_STAGE3D.bat دابل‌کلیک کن.
3) اگر پوشهٔ Data را پرسید، این مسیر را Paste کن و Enter بزن:
   C:\\Games\\EA Sports FC 27\\Data
4) صبر کن SUCCESS بنویسد.
5) فایل FC27_Stage3d_Output\\FC27_Stage3d_LocDBs_en.zip را
   در Dropbox پوشهٔ Games/FC 27 آپلود کن و بگو: رسید
"""
open(os.path.join(DIST, "README_FA.txt"), "w", encoding="utf-8").write(readme)

zpath = os.path.join(DIST, "FC27_Stage3d_LocDBs_Package.zip")
with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
    for n in ("Extract_FC27_Stage3d_LocDBs_en.ps1",
              "RUN_EXTRACT_STAGE3D.bat", "README_FA.txt",
              "stage3d_table.csv"):
        z.write(os.path.join(DIST, n), n)
print("package zip:", zpath, os.path.getsize(zpath), "bytes")
