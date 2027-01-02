#!/usr/bin/env python3
"""Generate Stage-3b (loc test) extractor package.

Extracts ~27 small assets from globals CAS archives:
- all 22 per-language fc_fsuitextdatabase_* stubs (compare instance fields
  across languages -> confirm what GUID1/GUID2/271376/59691 mean)
- a few main FE screen prefabs (string-section hunt: do prefabs embed
  English labels, or only loc keys?)
Uses the verified Stage-1 template with a custom slice table.
"""
import csv
import json
import os
import zipfile

ROOT = "/home/user/Game-Mod"
IDX = os.path.join(ROOT, "work/fc27_stage3_incoming/decoded/bundle_assets_984.csv")
LAYOUT = os.path.join(ROOT, "work/fc27_analysis/layout_parsed.json")
TPL = os.path.join(ROOT, "work/fc27_toc/Extract_FC27_74_Slices.template.ps1")
DIST = os.path.join(ROOT, "work/fc27_loc/stage3b_package")
os.makedirs(DIST, exist_ok=True)

layout = json.load(open(LAYOUT))
dir_by_dec = {str(c["persistentIndex"]): c["directory"]
              for c in layout["installChunks"] if c["persistentIndex"] is not None}

rows = list(csv.DictReader(open(IDX, encoding="utf-8")))
sel = []
# 1) all language stubs
sel += [r for r in rows if "fsuitextdatabase" in (r["name_or_guid"] or "")]
# 2) FE screen prefabs (Hypothesis B test)
WANT = [
    "telstarmainmenubackground_ecsprefab",
    "kickoffprematch_teammanagement_ecsprefab",
    "kickoffprematch_template_ecsprefab",
    "rivalry_menu_ecsprefab",
    "fc_buttonprompt_icon_ecsprefab",
]
for w in WANT:
    hits = [r for r in rows if r["kind"] == "ebx"
            and (r["name_or_guid"] or "").endswith(w)]
    assert hits, w
    sel.append(hits[0])

# dedupe by sha1
seen, uniq = set(), []
for r in sel:
    if r["sha1"] in seen:
        continue
    seen.add(r["sha1"])
    uniq.append(r)
sel = uniq
N = len(sel)
print("selected assets:", N)

slices, table = [], []
for idx, r in enumerate(sel, 1):
    chunk_dec = int(r["file_chunk"])
    s = {"Toc": r["toc"], "Bundle": r["bundle"],
         "ChunkHex": "0x%08x" % chunk_dec, "ChunkDec": chunk_dec,
         "Archive": int(r["file_archive"]), "Offset": int(r["file_offset"]),
         "Size": int(r["file_stored_size"]),
         "ExpectedDir": dir_by_dec[str(chunk_dec)]}
    slices.append(s)
    table.append({"index": idx, "asset_name": r["name_or_guid"],
                  "kind": r["kind"], "size_original": r["size"],
                  "sha1": r["sha1"], "toc": r["toc"], "bundle": r["bundle"],
                  "chunk_dec": chunk_dec, "archive": s["Archive"],
                  "offset": s["Offset"], "stored_size": s["Size"]})

tpl = open(TPL, encoding="utf-8").read()
M1, M2 = N + 1, N + 2
REPL = [
    ("FC27_74_Manifest_Slices.zip", "FC27_Stage3b_Assets.zip"),
    ("FC27_Slices_Output", "FC27_Stage3b_Output"),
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
ps_path = os.path.join(DIST, "Extract_FC27_Stage3b_Assets.ps1")
open(ps_path, "w", encoding="utf-8-sig", newline="\r\n").write(tpl)
print("wrote", ps_path)

bat = ("@echo off\r\nsetlocal\r\ncd /d \"%~dp0\"\r\n"
       "powershell.exe -NoProfile -ExecutionPolicy Bypass -File "
       "\"%~dp0Extract_FC27_Stage3b_Assets.ps1\" %*\r\n"
       "set EXITCODE=%ERRORLEVEL%\r\necho.\r\n"
       "if \"%EXITCODE%\"==\"0\" (\r\n"
       "  echo SUCCESS. Upload FC27_Stage3b_Output\\FC27_Stage3b_Assets.zip\r\n"
       ") else (\r\n"
       "  echo FAILED with code %EXITCODE%. See FC27_Stage3b_Output\\extraction_report.txt\r\n"
       ")\r\npause\r\nexit /b %EXITCODE%\r\n")
open(os.path.join(DIST, "RUN_EXTRACT_STAGE3B.bat"), "w",
     encoding="utf-8", newline="").write(bat)

with open(os.path.join(DIST, "stage3b_table.csv"), "w", newline="",
          encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(table[0].keys()))
    w.writeheader()
    w.writerows(table)

readme = f"""راهنمای استخراج تست مرحلهٔ 3b‏ FC 27 ({N} فایل کوچک)

هدف: مشخص کردن محل دقیق متن‌های منوی بازی. دو سؤال را با این فایل‌های کوچک جواب می‌دهیم:
۱) فایل‌های اشاره‌گر زبان‌ها (۲۲ فایل) را با هم مقایسه می‌کنیم تا معلوم شود ارجاع داخلشان به چه فایلی است.
۲) چند صفحهٔ اصلی بازی (از جمله صفحهٔ شروع/منوی اصلی) را بررسی می‌کنیم تا معلوم شود متن‌ها داخل خود صفحات‌اند یا جای دیگر.

روش اجرا (دقیقاً مثل مراحل قبل):
1) اجرای آزمایشی: RUN_EXTRACT_STAGE3B.bat -PreflightOnly -DataRoot "C:\\Games\\EA Sports FC 27\\Data"
2) اجرای کامل: RUN_EXTRACT_STAGE3B.bat -DataRoot "C:\\Games\\EA Sports FC 27\\Data"

بعد از اجرای موفق فقط این فایل را آپلود کنید:
   FC27_Stage3b_Output\\FC27_Stage3b_Assets.zip
در Dropbox داخل پوشهٔ Games / FC 27 آپلودش کنید و بنویسید «آپلود کردم». فایل‌های CAS را آپلود نکنید.
"""
open(os.path.join(DIST, "README_FA.txt"), "w", encoding="utf-8",
     newline="\r\n").write(readme)

pkg_zip = os.path.join(ROOT, "work/fc27_loc/FC27_Stage3b_LocTest_Package.zip")
with zipfile.ZipFile(pkg_zip, "w", zipfile.ZIP_DEFLATED) as z:
    for fn in ["Extract_FC27_Stage3b_Assets.ps1", "RUN_EXTRACT_STAGE3B.bat",
               "README_FA.txt", "stage3b_table.csv"]:
        z.write(os.path.join(DIST, fn), arcname="FC27_Stage3b_Extractor/" + fn)
print("package zip:", pkg_zip, os.path.getsize(pkg_zip))
for t in table:
    print(t["index"], t["asset_name"][:70], t["size_original"])
