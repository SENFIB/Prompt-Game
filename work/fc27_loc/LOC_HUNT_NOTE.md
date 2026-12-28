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
