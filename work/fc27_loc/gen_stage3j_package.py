#!/usr/bin/env python3
"""Generate Stage-3j (Arabic font TTFs) extractor package.

Font RES assets are raw TTFs. Extract from ui.toc fontconfig bundles
(chunk 2745175521 arch3):
- arabicsa file63 = RES30 fonts/fc-rimeecs-arabic (56964 B TTF)
- arabicsa file61 = RES28 fonts/winsoftpro-med (55184 B TTF)
- arabicsa file48 = RES15 fonts/jalliya (408292 B TTF)
- english  file52 = RES21 fonts/fc-rimeecs-cruyffsans-regular (120088 B, comparison)
"""
import csv
import json
import os
import sys
import zipfile

ROOT = "/home/user/Game-Mod"
sys.path.insert(0, os.path.join(ROOT, "work/fc27_toc"))
_src = open(os.path.join(ROOT, "work/fc27_toc/parse_fc27_toc.py"), encoding="utf-8").read()
_ns = {}
exec(_src[:_src.index('\nfiles=[')], _ns)
parse_toc = _ns['parse_toc']

LAYOUT = os.path.join(ROOT, "work/fc27_analysis/layout_parsed.json")
TPL = os.path.join(ROOT, "work/fc27_toc/Extract_FC27_74_Slices.template.ps1")
DIST = os.path.join(ROOT, "work/fc27_loc/stage3j_package")
os.makedirs(DIST, exist_ok=True)

layout = json.load(open(LAYOUT))
dir_by_dec = {str(c["persistentIndex"]): c["directory"]
              for c in layout["installChunks"] if c["persistentIndex"] is not None}

toc = parse_toc(os.path.join(ROOT, "work/fc27_tocs_incoming/extracted/ui.toc"))
want = {
    "win32/fonts/fontconfig_languageformat_arabicsa": [48, 61, 63],
    "win32/fonts/fontconfig_languageformat_english": [52],
}
sel = []
for b in toc["bundles"]:
    name = b.get("name") or ""
    if name in want:
        print(name, "region files:", len(b["files"]))
        for i in want[name]:
            f = b["files"][i]
            sel.append((name, i, int(f["loc"]["chunk"]), int(f["loc"]["archive"]),
                        int(f["offset"]), int(f["size"])))
sel.sort(key=lambda x: (x[0], x[1]))
N = len(sel)
print("selected slices:", N)
for s in sel:
    print(" -", s)

slices, table = [], []
for idx, (bundle, fi, chunk_dec, arch, off, size) in enumerate(sel, 1):
    s = {"Toc": "ui.toc", "Bundle": bundle,
         "ChunkHex": "0x%08x" % chunk_dec, "ChunkDec": chunk_dec,
         "Archive": arch, "Offset": off, "Size": size,
         "ExpectedDir": dir_by_dec[str(chunk_dec)]}
    slices.append(s)
    table.append({"index": idx, "bundle": bundle, "region_file_index": fi,
                  "chunk_dec": chunk_dec, "archive": arch,
                  "offset": off, "stored_size": size})

tpl = open(TPL, encoding="utf-8").read()
M2 = N + 2
REPL = [
    ("FC27_74_Manifest_Slices.zip", "FC27_Stage3j_ArabicFonts.zip"),
    ("FC27_Slices_Output", "FC27_Stage3j_Output"),
    ("Extracts exactly 74 bundle-manifest slices",
     f"Extracts exactly {N} Arabic font TTF files"),
    ("(74/74 verified)", f"({N}/{N} verified)"),
    ("-ne 74", f"-ne {N}"),
    ("exactly 74 entries", f"exactly {N} entries"),
    ("(74 slices)", f"({N} slices)"),
    ("all 74 slices fit", f"all {N} slices fit"),
    ("Extracting 74 slices", f"Extracting {N} slices"),
    ("{0:D3}/74", "{0:D3}/" + str(N)),
    ("-lt 76", f"-lt {M2}"),
    ("at least 76 (74 slices + 2 reports)",
     f"at least {M2} ({N} slices + 2 reports)"),
    ("DONE: 74/74", f"DONE: {N}/{N}"),
    ("74 manifest slices extraction report",
     f"{N} slices extraction report"),
]
for a, b in REPL:
    assert a in tpl, a
    tpl = tpl.replace(a, b)
assert "__SLICES_JSON__" in tpl
tpl = tpl.replace("__SLICES_JSON__",
                  json.dumps(slices, indent=1, ensure_ascii=False))
ps_path = os.path.join(DIST, "Extract_FC27_Stage3j_ArabicFonts.ps1")
open(ps_path, "w", encoding="utf-8-sig", newline="\r\n").write(tpl)
print("wrote", ps_path)

bat = ("@echo off\r\nsetlocal\r\ncd /d \"%~dp0\"\r\n"
       "powershell.exe -NoProfile -ExecutionPolicy Bypass -File "
       "\"%~dp0Extract_FC27_Stage3j_ArabicFonts.ps1\" %*\r\n"
       "set EXITCODE=%ERRORLEVEL%\r\necho.\r\n"
       "if \"%EXITCODE%\"==\"0\" (\r\n"
       "  echo SUCCESS. Upload FC27_Stage3j_Output\\FC27_Stage3j_ArabicFonts.zip\r\n"
       ") else (\r\n"
       "  echo FAILED with code %EXITCODE%. See FC27_Stage3j_Output\\extraction_report.txt\r\n"
       ")\r\npause\r\nexit /b %EXITCODE%\r\n")
open(os.path.join(DIST, "RUN_EXTRACT_STAGE3J.bat"), "w",
     encoding="utf-8", newline="").write(bat)

with open(os.path.join(DIST, "stage3j_table.csv"), "w", newline="",
          encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(table[0].keys()))
    w.writeheader()
    w.writerows(table)

readme = f"""راهنمای استخراج فونت‌های عربی مرحلهٔ 3j‏ FC 27 ({N} فایل)

هدف: فایل‌های TTF فونت‌های عربی بازی (WinSoftPro و رابط عربی و Jalliya) را استخراج
می‌کنیم تا پوشش حروف فارسی (گ، چ، پ، ژ، ی، ک) را چک کنیم و در صورت نیاز حروف
فارسی را با فونت فارسی قشنگ (شabnam) به فونت بازی اضافه کنیم.

روش اجرا (دقیقاً مثل مراحل قبل):
1) اجرای آزمایشی: RUN_EXTRACT_STAGE3J.bat -PreflightOnly -DataRoot "C:\\Games\\EA Sports FC 27\\Data"
2) اجرای کامل: RUN_EXTRACT_STAGE3J.bat -DataRoot "C:\\Games\\EA Sports FC 27\\Data"

بعد از اجرای موفق فقط این فایل را آپلود کنید:
   FC27_Stage3j_Output\\FC27_Stage3j_ArabicFonts.zip
در Dropbox داخل پوشهٔ Games / FC 27 آپلودش کنید و بنویسید «آپلود کردم». فایل‌های CAS را آپلود نکنید.
"""
open(os.path.join(DIST, "README_FA.txt"), "w", encoding="utf-8",
     newline="\r\n").write(readme)

pkg_zip = os.path.join(ROOT, "work/fc27_loc/FC27_Stage3j_ArabicFonts_Package.zip")
with zipfile.ZipFile(pkg_zip, "w", zipfile.ZIP_DEFLATED) as z:
    for fn in ["Extract_FC27_Stage3j_ArabicFonts.ps1", "RUN_EXTRACT_STAGE3J.bat",
               "README_FA.txt", "stage3j_table.csv"]:
        z.write(os.path.join(DIST, fn), fn)
print("wrote", pkg_zip, os.path.getsize(pkg_zip), "bytes")
