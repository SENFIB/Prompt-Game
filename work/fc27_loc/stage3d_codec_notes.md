# Stage3d codec hunt — session additions (2026-12-28)

Payloads: work/fc27_stage3d_incoming/decompressed/ (141 files, CAS codec 0x00 raw).
Families by head bytes:
- pkg02/pkg09: `48 00 00 0c 1e|1f 00 bb 80 40 ...` (bb8040 @6)
- pkg03/pkg05: `01 10 06 c0 00 00 00 14 00 00 0x cc|00 16 14 bb 80 40 ...` (bb8040 @14)
  pkg03 vs pkg05 heads identical up to byte 10, then `00 cc` vs `01 00`.
  Shared literals: `16 14 bb 80 40`, then `04 00 03 00 01 00 f0 05` @~0x18,
  frequent `c0` bytes in 0x28-0x60 region.

pkg03#024 structure re-verified: sparse clusters
[0..413],[2718..2739],[5044..5065],[7370..7400],[9705..9727],[12032..12054],
dense from ~12288. Motif records `c9 16 00 09 00 10 d6 00 00 03 48 00 00 00 40
00 00 69 00 00 00 08` @392/2718/5044 (stride 2326), `c9 17 ... 00 11 d6 ff 80
00 03 48...` @7378/9705/12032 (stride 2327), followed by long zero runs.
BE u16 &0x3FFF == stride exactly. Bodies are ~99% zero => NOT compressed quanta;
file looks like sparse tables + bit-packed region. pkg02 is dense throughout
(zero% 3.7) so same container, different density profile.

NEW NEGATIVES this session:
- zstd (pip zstandard 0.26): frame decompress @0/4/6/13 all fail on 001/002/003/004.
- LZ4 block (python-lz4): whole-file @0..16 (expect 64K/256K/1M) fail;
  per-motif segments @392/2718/5044/7378 skip0/2/4/6 expect 4K..595457 fail.
- Oodle with PROPER init (new harness /tmp/oztry including kraken_nm.cpp,
  Kraken_Create scratch + Kraken_DecodeStep loop): scanning payloads for valid
  2-byte stream headers ((b0&0xF)==0xC, (b0>>4)&3==0, type in {5,6,10,11,12})
  gives exactly random density (~1/1638/offset): pkg02#001 10 hits/18676 B.
  Trying hits @5409(8c0c),7209(8c85),7188(0c05) -> FAIL/ZERO-PROGRESS.
  => NOT a standard ooz stream anywhere. (Old rawq2 segfaults were harness bugs.)
- LZHAM (built from github richgel999/lzham): lzham_decompress_memory at
  bb8040 offsets returns SUCCESS+0 bytes for BOTH families — but also at random
  offsets (20/500/5000 in pkg02): ~25% false-positive "empty stream" SUCCESS.
  Streaming API (lzham_decompress_init+decompress) correctly rejects (status14
  FAILED_BAD_SYNC_BLOCK). => LZHAM ruled out; memory-API SUCCESS+0 is a trap.

Font leads (bundle_assets_984.csv):
- Main UI font = Cruyff Sans. 7 fontcollection EBXs:
  fonts/fontcollection-fc-rimeecs-cruyffsans-{regular,medium,bold},
  cruyffsansexpanded-{light,bold,heavy}, cruyffsanscondensed-medium
  (all bundle win32/fc/fc_gameconfig, globals.toc chunk 2745175521 arch1,
   sizes 1060-1108, stored 445-483).
- Stage3h package prepared (work/fc27_loc/FC27_Stage3h_Fonts_Package.zip,
  sha256 a790703a..., Dropbox id:nMUUWxQPPxsAAAAAAAATwQ,
  link scl/fi/ciyekufuoijj8d2bsafl8 rlkey tqwff54ojp5sfskwukeqxbdz2)
  to extract those 7 EBXs on user PC -> follow imports to font data assets.
- Local Stage3 slices are manifest-only (region file 0); asset bodies NOT
  present locally, CSV file_offset cannot carve them (offsets are CAS-absolute;
  slice600 asset rel computed 1154193 > slice len 568112). Asset extraction
  must go through runner packages (Stage3b pattern), as Stage3h does.

Web check: FsUITextDatabase = BinaryChunk(0x39000)+HistogramChunk(0x39001)
confirmed (NFSToolHB README). FMT supports FC27 PC but is a Windows GUI tool;
no ready decoder for the Stage3d container found.

NEXT: (1) user runs Stage3h, uploads output -> parse fontcollection imports;
(2) Stage3d: consider ANS/Huffman-coded string-table format (header small ints,
c0-density bitstream) or Frostbite-native DB container; compare de/fr pkg02
payloads (needs small runner package) for structural diffing.

## Font update (Stage3h/3i, 2026-12-28)
- Stage3h output fetched (run 52320348985): 7 FontCollection EBXs decoded OK
  (CAS codec 0x19). Each lists font names: FC-RimeECS-CruyffSans-* (Latin),
  Japanese, TraditionalChinese (ARHeiti2BoldB5/ARNewcuheiGBBold), SimplifiedChinese
  (EAMediumSC/EAMedium), **FC-RimeECS-Arabic**, Korean, Turkish(EAExpandedHeavy_Turkish).
  => Game ships an Arabic-script font; Persian glyphs likely covered (U+0600 block).
- FontCollections live in bundle win32/fc/fc_gameconfig (globals.toc). Parsed
  instance: ~27 entries of [u32,u32=0,i32 disp,u32=0] string pointers.
- Actual font data: ui.toc bundles win32/fonts/fontconfig_languageformat_<lang>
  (21 bundles, chunk 2745175521 arch3). Each: 61 region files; file0=manifest
  (4512 B, arabicsa 4770), files1-30 per-language small (192-281 B),
  files31-58 SHARED across languages (identical CAS offsets, 26-85 KB each =
  glyph/texture data), file59 3352 B, file60.
- TOC inline manifests are all external (parse_toc manifest=None for 97180
  bundles) — asset names must come from CAS region-file-0 manifests via runner.
- Stage3i package prepared: arabicsa+english files {0,1..30,59,60} + shared
  31/32/46 from arabicsa = 69 slices.
  Zip work/fc27_loc/FC27_Stage3i_FontConfig_Package.zip 12312 B
  sha256 e85767fb..., Dropbox id:nMUUWxQPPxsAAAAAAAATzw,
  link scl/fi/g61snwkqnrv8n8jjvinvu rlkey 8vqn4ytp0ook97lc9i9g9gev3.
  User to run + upload FC27_Stage3i_FontConfig.zip.

## Font update 2 (Stage3i parsed, 2026-12-28)
- Stage3i output fetched (run 52322936006, 200443 B): 69 slices, 67 decoded.
  Manifest region files (file0) are NOT CAS-block framed: parse_manifest
  directly on raw bytes (native DB; starts 0000xxxx d68e799d...).
- arabicsa bundle = english bundle + fonts/winsoftpro-med (EBX314/RES55184)
  + fonts/fc-rimeecs-arabic (EBX324/RES56964). Region files: 1 manifest +
  EBXs (files1..32 arabicsa / 1..30 english) + RESs (files33..64 / 31..60).
- All font RES (rtype 0x63994c5) are RAW TTF FILES (sfnt 0x00010000,
  glyf/cmap/GSUB/post...). Verified on serieabarlow + expanded-heavy +
  serieamono-digitsbold TTFs.
- Font EBX (type cf1b9e6d...): strings [Fonts/<Name>, Rime-<Name>];
  instance has res GUID ref @~80 and float 500.0 (arabic) vs 400.0 (latin) @96.
  fc-rimeecs-arabic EBX strings: Fonts/FC-RimeECS-Arabic, Rime-WinSoftPro-Med-Arabic.
- Repo already has Persian font: farsisaz/fonts/Shabnam{,-Bold,-Medium}.ttf.
- Stage3j package prepared: arabicsa files 48 (jalliya RES), 61 (winsoftpro-med
  RES), 63 (fc-rimeecs-arabic RES) + english file52 (cruyffsans-regular RES).
  Zip FC27_Stage3j_ArabicFonts_Package.zip 10795 B sha256 1184a2d3...,
  Dropbox id:nMUUWxQPPxsAAAAAAAAUGg link 43wc8k44vz328cv941viu rlkey fhbe9zwytmnctidc72a1h4utp.
  Next: check Arabic TTF cmaps for Persian chars (U+067E,U+0686,U+06AF,U+0698,
  U+06CC,U+200C,U+060C,U+061F); if missing, merge Shabnam glyphs into WinSoftPro
  TTF (fontTools) and patch via append-to-cas_03 + ui.toc region offset patch.

## Font update 3 (Stage3j TTF coverage, 2026-12-28)
- Stage3j output fetched (run 52333595852): arabicsa f48/f61/f63 + english f52
  decoded (CAS 0x19) -> jalliya.ttf (408292), winsoftpro-med.ttf (55184),
  fc-rimeecs-arabic.ttf (56964), cruyffsans-regular.ttf (120088). Sizes match manifest.
- fc-rimeecs-arabic.ttf == winsoftpro-med.ttf content-wise (both "WinSoft Pro
  Medium", 464 glyphs; arabic one has 319 cmap entries vs 309).
- COVERAGE of our 43 Persian chars (en00 FA set): BOTH WinSoftPro TTFs miss ONLY
  U+00AB, U+00BB, U+2026 (guillemets/ellipsis; CruyffSans Latin font has those,
  fallback expected). ALL Persian-specific letters present: U+067E,U+0686,
  U+06AF,U+0698,U+06CC,U+06A9,U+200C,U+060C,U+061F,U+0622,U+0623,U+0624,U+0626,
  U+066A etc. => Persian text should render with the game's own Arabic font
  via Rime cmap fallback. PENDING user confirmation in Edit Player screen.
- Jalliya: 31872 glyphs but cmap 346 (no Arabic block) = Latin display font.
- If prettier font wanted later: swap WinSoftPro TTF res content with Shabnam
  (farsisaz/fonts/Shabnam.ttf) via append-to-cas_03.cas + ui.toc region offset
  patch (Stage3g-style). Only if user asks / after main texts work.
- Dropbox cleanup done this round (user instruction): deleted consumed
  Stage3f/3h/3i/3j packages+outputs from /Games/FC 27 root; kept Stage3g
  install zip + 01_Packages/02_Reports/03_User_Outputs/Original_TOCs/04_Production.
