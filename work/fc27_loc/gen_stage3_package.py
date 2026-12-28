#!/usr/bin/env python3
"""Generate Stage-3 (loc hunt) extractor package.

Extracts the bundle-manifest slice of EVERY bundle in globals.toc (869) and
globalsfull.toc (115) using the verified Stage-1 template. Purpose: decode
all manifests locally and locate the asset (by GUID) that the English
FsUITextDatabase stub references — the central UI string blob
(~271,376 bytes / ~59,691 strings per the stub's instance fields).
"""
import csv
import json
import os
import re
import zipfile

ROOT = "/home/user/Game-Mod"
ALL = os.path.join(ROOT, "work/fc27_analysis/all_bundle_manifests.csv")
LAYOUT = os.path.join(ROOT, "work/fc27_analysis/layout_parsed.json")
TPL = os.path.join(ROOT, "work/fc27_toc/Extract_FC27_74_Slices.template.ps1")
DIST = os.path.join(ROOT, "work/fc27_loc/stage3_package")
os.makedirs(DIST, exist_ok=True)

layout = json.load(open(LAYOUT))
dir_by_dec = {str(c["persistentIndex"]): c["directory"]
              for c in layout["installChunks"] if c["persistentIndex"] is not None}

rows = list(csv.DictReader(open(ALL, newline="", encoding="utf-8")))
sel = [r for r in rows if r["toc"] in ("globals.toc", "globalsfull.toc")]
# stable order: globals.toc then globalsfull.toc, original CSV order inside
sel.sort(key=lambda r: (0 if r["toc"] == "globals.toc" else 1,))
print("selected bundles:", len(sel))
assert len(sel) == 984, len(sel)


def out_name(idx, toc, bundle):
    leaf = bundle.split("/")[-1]
    leaf = re.sub(r"[^A-Za-z0-9._-]", "_", leaf)
    tocshort = toc[:-4] if toc.endswith(".toc") else toc
    name = f"{idx:03d}__{tocshort}__{leaf}.bin"
    return name[:180] + ".bin" if len(name) > 180 else name


slices, table = [], []
for idx, r in enumerate(sel, 1):
    toc, bundle = r["toc"], r["bundle"]
    chunk_dec = int(r["manifest_chunk_hex"], 16)
    chunk_hex = "0x%08x" % chunk_dec
    expected_dir = dir_by_dec[str(chunk_dec)]
    s = {"Toc": toc, "Bundle": bundle, "ChunkHex": chunk_hex,
         "ChunkDec": chunk_dec, "Archive": int(r["manifest_archive"]),
         "Offset": int(r["manifest_offset"]),
         "Size": int(r["manifest_stored_size"]), "ExpectedDir": expected_dir}
    slices.append(s)
    table.append({"index": idx, "toc": toc, "bundle": bundle,
                  "chunk_hex": chunk_hex, "chunk_dec": chunk_dec,
                  "expected_dir_from_layout": expected_dir,
                  "archive": s["Archive"], "offset": s["Offset"],
                  "stored_size": s["Size"],
                  "output_filename": out_name(idx, toc, bundle)})

total = sum(s["Size"] for s in slices)
print("total stored bytes:", total)

tpl = open(TPL, encoding="utf-8").read()
REPL = [
    ("FC27_74_Manifest_Slices.zip", "FC27_Stage3_Manifests.zip"),
    ("FC27_Slices_Output", "FC27_Stage3_Output"),
    ("Extracts exactly 74 bundle-manifest slices",
     "Extracts exactly 984 bundle-manifest slices"),
    ("(74/74 verified)", "(984/984 verified)"),
    ("-ne 74", "-ne 984"),
    ("exactly 74 entries", "exactly 984 entries"),
    ("(74 slices)", "(984 slices)"),
    ("all 74 slices fit", "all 984 slices fit"),
    ("Extracting 74 slices", "Extracting 984 slices"),
    ("{0:D3}/74", "{0:D3}/984"),
    ("-lt 76", "-lt 986"),
    ("at least 76 (74 slices + 2 reports)",
     "at least 986 (984 slices + 2 reports)"),
    ("DONE: 74/74", "DONE: 984/984"),
    ("74 manifest slices extraction report",
     "984 manifest slices extraction report"),
]
for a, b in REPL:
    assert a in tpl, a
    tpl = tpl.replace(a, b)
assert "__SLICES_JSON__" in tpl
tpl = tpl.replace("__SLICES_JSON__", json.dumps(slices, indent=1, ensure_ascii=False))
ps_path = os.path.join(DIST, "Extract_FC27_Stage3_Manifests.ps1")
open(ps_path, "w", encoding="utf-8-sig", newline="\r\n").write(tpl)
print("wrote", ps_path, len(tpl))

bat = ("@echo off\r\nsetlocal\r\ncd /d \"%~dp0\"\r\n"
       "powershell.exe -NoProfile -ExecutionPolicy Bypass -File "
       "\"%~dp0Extract_FC27_Stage3_Manifests.ps1\" %*\r\n"
       "set EXITCODE=%ERRORLEVEL%\r\necho.\r\n"
       "if \"%EXITCODE%\"==\"0\" (\r\n"
       "  echo SUCCESS. Upload FC27_Stage3_Output\\FC27_Stage3_Manifests.zip\r\n"
       ") else (\r\n"
       "  echo FAILED with code %EXITCODE%. See FC27_Stage3_Output\\extraction_report.txt\r\n"
       ")\r\npause\r\nexit /b %EXITCODE%\r\n")
open(os.path.join(DIST, "RUN_EXTRACT_STAGE3.bat"), "w",
     encoding="utf-8", newline="").write(bat)

with open(os.path.join(DIST, "stage3_table.csv"), "w", newline="",
          encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(table[0].keys()))
    w.writeheader()
    w.writerows(table)

readme = f"""راهنمای استخراج مرحلهٔ سوم FC 27 (پیدا کردن محل متن‌های بازی — ۹۸۴ مانیفست)

این بسته ادامهٔ مراحل قبلی است. هدف این مرحله: پیدا کردن فایلی که متن‌های منو و
رابط کاربری بازی داخلش ذخیره شده‌اند.

در مرحلهٔ دوم مشخص شد که متن‌های انگلیسی منوها احتمالاً در یک فایل بزرگ (حدود
۲۷۱ کیلوبایت، نزدیک ۶۰ هزار رشته) ذخیره شده‌اند که ارجاع آن داخل یک فایل
اشاره‌گر کوچک در بازی بود، ولی جای دقیق آن مشخص نبود. برای پیدا کردنش لازم است
فهرست (مانیفست) همهٔ باندل‌های دو فایل اصلی بازی (globals.toc و globalsfull.toc)
بررسی شود.

این اسکریپت:
- فهرست ۹۸۴ باندل را از فایل‌های CAS بازی شما می‌خواند (فقط خواندنی؛ هیچ فایل بازی تغییر نمی‌کند).
- برای هر باندل اندازه و هش را بررسی می‌کند و در صورت خطا متوقف می‌شود (ZIP ناقص تحویل نمی‌دهد).
- مجموع داده حدود {(total/1e6):.0f} مگابایت است؛ اجرای کامل چند دقیقه طول می‌کشد.

روش اجرا:
1) اجرای آزمایشی (فقط بررسی، چیزی استخراج نمی‌شود):
   RUN_EXTRACT_STAGE3.bat -PreflightOnly -DataRoot "C:\\Games\\EA Sports FC 27\\Data"

2) اجرای کامل:
   RUN_EXTRACT_STAGE3.bat -DataRoot "C:\\Games\\EA Sports FC 27\\Data"

اگر مسیر بازی شما فرق دارد، به‌جای مسیر بالا مسیر پوشهٔ Data بازی خودتان را بگذارید
(همان پوشه‌ای که layout.toc و زیرپوشهٔ Win32 کنار هم هستند).

اگر مسیر خواست، فقط مسیر پوشهٔ Data را بچسبانید و Enter بزنید؛ چسباندن کل دستور
RUN_EXTRACT_STAGE3.bat هم پذیرفته می‌شود.

بعد از اجرای موفق، فقط این فایل را آپلود کنید:
   FC27_Stage3_Output\\FC27_Stage3_Manifests.zip
در Dropbox داخل پوشهٔ Games / FC 27 آپلودش کنید و بنویسید «آپلود کردم».
فایل‌های CAS بازی را اصلاً آپلود نکنید.

اگر خطایی رخ داد، اسکریپت فایل کوچک FC27_extractor_error.txt را کنار پوشهٔ خروجی
می‌سازد؛ همان فایل متنی را بفرستید.

فایل stage3_table.csv فقط جدول ۹۸۴ باندل است؛ برای اجرا لازم نیست کاری با آن بکنید.
"""
open(os.path.join(DIST, "README_FA.txt"), "w", encoding="utf-8",
     newline="\r\n").write(readme)

pkg_zip = os.path.join(ROOT, "work/fc27_loc/FC27_Stage3_LocHunt_Package.zip")
with zipfile.ZipFile(pkg_zip, "w", zipfile.ZIP_DEFLATED) as z:
    for fn in ["Extract_FC27_Stage3_Manifests.ps1", "RUN_EXTRACT_STAGE3.bat",
               "README_FA.txt", "stage3_table.csv"]:
        z.write(os.path.join(DIST, fn), arcname="FC27_Stage3_Extractor/" + fn)
print("package zip:", pkg_zip, os.path.getsize(pkg_zip))
json.dump({"total_stored_bytes": total, "slice_count": len(slices)},
          open(os.path.join(DIST, "generator_summary.json"), "w"), indent=1)
