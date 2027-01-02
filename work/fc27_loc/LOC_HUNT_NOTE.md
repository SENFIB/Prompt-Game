# FC27 UI-text hunt — status (Stage 3)

## Parser
`work/fc27_toc/ebx_strings.py` — Python port of the layout parts of
Kalmarv/frostbite-formats `ebx/decode.rs` (GPL-3.0 upstream): RIFF chunk walk,
EFIX (file GUID, type GUIDs/signatures, instance offsets, imports, relocation
offset lists, arrays/boxed/strings section offsets), EBXX counts, and full
dump of the EBXD string section. FC27 files have **no REFL/RFL2 chunk**, so
full typed decode needs the game type registry; layout/string extraction works.

## Key evidence
- `fc_fslocalizationasset` (slice59) imports all 22 per-language
  `fc_fsuitextdatabase_*` stubs (EFIX imports verified; English stub
  file_guid `bd73f616ba45224fb2e0c48b72b002f5`, class/instance GUID
  `4da176b7cc831b4db29818ac202f14ae`).
- The English stub (340 B) is a pointer stub. Its single instance holds
  (data-relative): CString → own name @+40, zeros @+44,
  GUID1 `52eb96b8d0657a02bba4716a070d4bcd` @+48,
  GUID2 `552876ba364f9e8b6f9934488e3ed58d` @+64,
  u32 `271376` @+80, u32 `0` @+84, u32 `59691` @+88.
  Working hypothesis: GUID1/GUID2 identify the real text DB asset,
  271376 = blob bytes, 59691 = string count (avg 4.5 B/string — fits).
- GUID1/GUID2 (raw + word/full/u16 swaps) and sizes 271376/59691 appear
  **nowhere** in the 74-slice index (72,270 assets) → the DB asset lives in
  another globals.toc/globalsfull.toc bundle.
- String-section corpus of all 689 Stage2 assets (`stage2_strings.json`):
  613 EBX parsed, 24,432 strings, **no UI sentences** (only 2 sample lines in
  the subtitles-settings prefab). UI labels are loc-key references; texts are
  in the external DB blob.

## Stage 3 package (this commit)
`stage3_package/` (zip: `FC27_Stage3_LocHunt_Package.zip`, 72 KB) — extracts
the bundle-manifest slice of all 869 globals.toc + 115 globalsfull.toc
bundles (984 slices, 37.5 MB stored) from the user's CAS archives, same
verified template as Stage 1.

## Next steps when manifests arrive
1. Decode all 984 manifests (adapt `decode_manifests.py` input) →
   full globals asset index.
2. Search GUID1/GUID2 (all byte variants) in asset names/GUIDs.
   - If chunk GUID → Phase B extractor for that one asset (~271 KB blob).
   - If EBX file GUID → extract `localization/uitext/database`-named EBXs
     from the index and match EFIX file_guids.
3. Parse the blob format (likely: count + offset table + strings, or plain
   NUL-separated pool) → extract ~59,691 English UI strings → translate with
   FarsiSaz corpus → plan re-import (Frosty/.fifamod route).

## Stage 3 results (984 manifests decoded, 309,780 assets)
- All globals assets stored in base chunk 2745175521; globalsfull in 2745175526.
  ZERO assets in language chunks (e.g. /en 2268921989) -> language content
  lives in separate per-language superbundles with their own TOCs (not yet
  uploaded; only 6 TOCs on hand, en.toc is a 620B stub).
- GUID1/GUID2 not found in: 984-manifest chunk GUIDs (2,895), globals+
  globalsfull TOC chunk tables (103,786 chunks), SHA1 windows of stub
  instance vs 160,708 asset SHA1s. No asset of size 271376.
- Hypothesis updated: GUID1/GUID2 likely (file_guid, class_guid) of the
  per-language DB EBX inside installpackage_00/<lang> superbundle.
  Next: upload of ALL *.toc from Data/win32 + Stage3b test package
  (22 stubs field comparison + FE screen prefab string test).

## Stage3b results (22 stubs + 5 FE prefabs, all decompressed)
Stub instance fields (data-relative), compared across 22 languages:
- +32 u32=2 const; +36 bytes 00b10000 const; +40 CString disp=88 (own name)
- +48 GUID1: varies per language (english 52eb96b8d0657a02bba4716a070d4bcd)
- +64 GUID2: varies per language (english 552876ba364f9e8b6f9934488e3ed58d)
- +80 u32=270608 CONST all languages (pool/block size?)
- +84 u32 = LANGUAGE INDEX (english=0, french=1, german=2, spanish=3,
  spanishmex=4, italian=5, japanese=6, russian=7, polish=8, dutch=9,
  portugese=10, traditionalchinese=11, simplifiedchinese=12, korean=13,
  czech=14, brazilianportuguese=15, arabicsa=16, swedish=17, norwegian=18,
  danish=19, turkish=20, worstcase=23)
- +88 u32 = STRING COUNT (english=59691, worstcase=54897, others ~24-28k)
GUID hunt: all 44 GUIDs (22x2) x 5 byte-variants searched in globals+
globalsfull TOC chunk tables (103,786 chunks), 984 manifest chunk lists
(2,895 chunks), Stage2 EBX file GUIDs -> ZERO hits. Conclusion: GUID1/GUID2
reference per-language DB assets inside installpackage_00/<lang>
superbundles; their TOCs not yet uploaded (only 6 TOCs on hand).
FE screen prefabs (mainmenubackground, kickoffprematch x2, rivalry_menu,
buttonprompt): string sections hold widget/field names + loc keys; only
sample sentences ("Enter Team Management", "Within 3 next matches, score
at least 5 goals.", "Won the rivalry and got all the rewards") ->
Hypothesis B (prefab-embedded labels) REJECTED for main UI; central DB
(Hypothesis A) confirmed as the text source.
NEXT: user uploads ALL *.toc from Data/win32 -> parse /en TOC -> locate
GUID1/GUID2 assets -> Phase C extractor for English DB (~270KB pool,
59,691 strings) -> translate corpus -> re-import planning.

## BREAKTHROUGH (2026-12-28): English loc DB located in installpackage_00/en
User uploaded FC27_All_TOCs.zip (110 .toc, 30,910,665 B, sha256
70639ecb71c0b44e7e00428ae8a1d013d6e5488527c2aeb745d02f9e4e5747a1),
fetched via workflow fetch-tocs.yml run 52294126591, extracted to
work/fc27_tocs_incoming/extracted/.
Stub GUIDs recomputed properly (stub_guids_v2.json; note stub +88 is the
per-language DB *byte size*, en=59691, NOT a string count).
Raw search: 30 of 44 GUIDs found (fullrev byte order) in
superbundlelayout/installpackage_00/<lang>/loc/<lang>.toc @ offsets 628/648.
ENGLISH DB FOUND - installpackage_00/en/loc/en.toc has exactly 2 chunks:
  GUID1 52eb96b8d0657a02bba4716a070d4bcd  chunk 2268921989 arch 1 off 0    size 371
  GUID2 552876ba364f9e8b6f9934488e3ed58d  chunk 2268921989 arch 1 off 371  size 21433
Stage3c extractor package generated (gen_stage3c_package.py + template):
work/fc27_loc/stage3c_package/ (ps1, bat, README_FA, table, zip 10650 B),
uploaded to Dropbox /Games/FC 27/FC27_Stage3c_LocDB_Package.zip.
NEXT: user runs extractor -> FC27_Stage3c_LocDB_en.zip -> decompress (ooz)
-> parse string pool (expect ~59691 B decoded) -> translate corpus ->
re-import plan (CAS re-encode / replace en chunks with Persian DB).
Other en loc superbundles exist too: installpackage_02 (23 chunks),
03 (105 chunks, MBs), 05 (12), 09 (1) - investigate after en_00 parse.

## Stage3c parsed: en_00 loc DB format cracked (2026-12-28)
Slices decompressed (ooz): G1 371->270608 B (== stub +80 const),
G2 21433->59691 B (== stub +88 en). So stub fields are DECODED SIZES.
G2 format: 20B header [u32 type|0x39000, u32 size-8, u32 n_entries=966,
u32 table_off=140, u32 table_end=7868], "Default\0" + zero pad to 140,
entry table @140: 966 x (u32 key_hash sorted asc, u32 pool_off),
entry0=(0,0); string pool @7868 (51823 B, ~Latin1, 0x81=' right quote).
Entry pool_off points INSIDE the intended string (mostly 7 chars before
its end); intended text = maximal NUL-terminated pool string containing
the offset (runtime scans back). 965 entries, 771 distinct texts,
len 2..189. Corpus: work/fc27_loc/en00_corpus.csv/.json.
G1: 99.9% zeros; sparse clusters; last 60B = Huffman freq text fragment
"Entry = 0x2026 Char = '_' Frequency = 3 (0.01%)" - role TBD (only 189
nonzero bytes; NOT a per-entry index). Rebuild plan: keep entry hashes
+ G1, rebuild pool with Persian texts, entry offsets recomputed.
Stage3d package: 141 remaining en loc chunks (02:23/1.0MiB, 03:105/39.1MiB,
05:12/6.5MiB, 09:1/0.3MiB = 46.9MiB) - gen_stage3d_package.py, uploaded.

## Stage3d result: 141 chunks are bit-packed binary, NOT plain DBs (2026-12-28)
All 141 decompressed OK (CAS codec 0 = raw stored). NONE has G2 header.
Heads are bit-packed (pkg02/09 w0=0x0C000048, pkg03/05 w0=0xC0061001),
no readable text (longest ASCII = gibberish). Not XOR (artifact), not
Kraken/Leviathan (ooz fails), Bitknit_Decode segfaults. LZNA quantum
walk drifts. 0 GUID hits in Stage2 EBX corpus. Verdict: probably
bit-packed mesh/texture/other assets of those superbundles, or packed
loc DBs in an unidentified Frostbite bitstream format - OPEN.
Note pkg03: en=105 chunks vs de/fr=2 chunks (~640KB ea) - en toc also
registers shared assets; de/fr pairs may be packed pkg03 loc DBs.
bundle_assets_984.csv regenerated locally (108MB, NOT committed -
regenerate via join_stage3.py from Stage3 zip).
NEXT TEST (Stage3e): 24 largest FE screen prefabs - check if UI text
lives as EBX prefab string literals (rivalry_menu had 3 sentences).
If yes: full 16,592-prefab extraction (76.5MiB) with runner-side
string extraction (avoid committing big zip).

## Stage3e test verdict: prefab literals are NOT display texts (2026-12-28)
24 FE/FUT screen prefabs parsed: 4407 strings, only 5 "sentences" and
they are dev comments. Prefab strings = binding expressions, widget/
property names. Display text comes from loc DB via component
"localizestringfromlocaldatabase". Stage3f: extract that component
EBX (1892B) to read its DB reference (imports/file GUID).
