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

## Update 4 (2026-12-28): pkg02/pkg09 container CRACKED; pkg03/05 structure; codec still unknown

### pkg02/pkg09 record format (VERIFIED tiling to EOF, pkg02#001 + pkg09)
- File = groups. Group = [0x48 hdr record][0x44 data records][0x45 end record].
- Record = [u8 tag][u24 BE total_len incl 4B header][payload len-4].
- 0x48 payload (8B): `40 00`-ish params; e.g. `1e 00 bb 80 40 00 ba af` / `1e 00 bb 80 40 01 3f d7` (byte5 = group idx 0,1,2...; bytes6-7 = checksum-like; `bb 80` const across pkg02/03/09).
- 0x44 payload = [BE u32 dstSize][u8 flag/stream0][data]. dstSize: 960 dominant (8328×), 648 (138×), rare others (312/591/103/632/952..., min27 max14976). payload[4]: 0x78 (4429×) / 0xf8 (4175×) — differ only bit7; rare 0x62/0x66. payload[0:2] always 0000.
- 0x45 payload: 1-3 zero bytes.
- pkg02#001: 141 records (2×48, 137×44, 2×45) exact EOF. Group1 dst sum 47791 (hdr `bb 80`=48000=50×960 rounded).

### Codec negatives NEW (do not rerun)
- Raw quanta at payload+4..+8: Kraken6/Mermaid10/Leviathan12 all -1; LZNA assert `n<=8` (2nd stream hdr byte `f5`>>4=15) at p4/p5/p6/p8; Bitknit per-record + continuous (state-carry, clamped harness /tmp/bkcont2 + bitknit_safe) = noise.
- refpack-rs port (raw, zero-window lenient): garbage/index errors at p0/p2/p4/p5/p6. First Short/Medium commands have offset>pos at every offset.
- LZO1X (faithful port of kernel lzo1x_decompress_safe.c): p4 0x78>17 literal-run 103 > avail 98 → EOF; p5 lookbehind error @13.
- LZSS Okumura variants (fill 00/20, msb/lsb, inv, r0=N-F/0): input exhausted at ~367/960 → wrong.
- Per-record XOR sweep: single-byte XOR ×256 + repeating keys (`000003c0`, `03c0`, ...) × {deflate raw/zlib, brotli, lz4block@960/648/4096, zstd} = NO HITS. (brotli/zstandard/lz4 pip-installed OK.)
- Bit-reversed / nibble-swapped / byte-reversed / global-bitrev deflate: fail.
- LZ4 first-token offset invalid even with dict (rec12 needs 23KB dict at stream start). Snappy len-varint mismatch (120 vs 648). Zstd block headers impossible sizes.

### pkg03/pkg05 structure
- Header 16B BE u32s: [0x011006c0][20][word2 var 144..604][0x1614bb80]. Files diverge from @10 (word2) — no shared table; `04 00 03 00 01 00 f0 05 bc c3 c0 02 06 00` substring near-shared but offset-shifted (pkg03@22 vs pkg05@23).
- Section1 @16..word2: c0/c1/c2/c3-token regime (~@48 onward in #024). Section2 @word2..~380: BE u16 tokens mostly [0x500..0x8ff] (71+ tokens, dup symbols → NOT (len,sym) Huffman table; Kraft 0.887 @71 toks).
- Sparse region @~512..14336: 99% zeros, motif `c9 16 00 09 00 10 d6 00 00 03 48 00 00 00 40 00 00 69 00 00 00 08` every ~2326B (positions 401,2727,5053,7388,9715,12042 in #024).
- Dense region @14336+: motif core `\x03\x48\x00\x00\x00\x40\x00\x00\x69\x00\x00\x00\x08` ×2867 in #024; gaps: 18 (735×), 19 (734×), ~141-160 common, max 2335. LE u32 motif fields: 0x4803=18435, 0x4000=16384, 0x69=105.
- pkg09 = pkg02 format (1187 records exact EOF) but rec@12 payload has ~260 zero bytes trailing inside record (data ends ~@166, record len 414).

### Asset archaeology
- FsLocalizationAsset (`167__...fc_fslocalizationasset.bin`, 1296B): imports = 22 FsUITextDatabase stubs ONLY (incl. bd73f616 English). Does NOT reference pkg02/03 chunks. Instance array @128: u32 pairs (lang/import idx permuted odds/evens) — parse TBD if needed.
- Slice454 (ui.toc default_settings bundle) manifest: 3832 files; assets `globals/localization/databases/fc_fsuitextdatabase_<lang>` ×22 + `..._worstcase` + `globals/localization/fc_fslocalizationasset`. English stub sha1 7422d3fa (340B = stub22).
- `bundle_assets_984.csv` was LOST in a reset; regenerated partially (74-index CSVs in work/fc27_slices_incoming/decoded/ via decode_manifests main). 984 join can be regenerated with join_stage3.py + /tmp/st3man slices if needed.

### Next avenues
- Legacy T3DB loc files (Data\loc\*.db / eng_us.db): db-kit documents FC27 LanguageStrings1 (gFXC) / LanguageStrings2 (dMSI) tables (hashid/sourcetext/stringid). Need user file listing/upload to test if game reads them.
- Codec likely EA-custom Rime entropy codec; pkg02 record data may need table from pkg03 sections (cross-ref TBD).

## Update 5 (2026-12-28): NO legacy loc DBs in FC27; Stage3g verified installed
- Stage3k collector ran on user PC (script had R-alias bug: `R` = Invoke-History; fixed Log rename + bat BOM-less, re-uploaded v2 same Dropbox path/link).
- Findings from user console output (game = C:\Games\EA Sports FC 27):
  - `Data\loc` NOT FOUND; root `loc` NOT FOUND; `Data\Win32\loc` FOUND: 14 files ×620B = <lang>.toc pointers (br cs da de en es fr it no pl pt ru sv tw). Missing ja/nl/cn/ko/ar/tr/es-mx/wc loc tocs live elsewhere (likely superbundlelayout root loc — minor).
  - **ZERO `.db` files anywhere under Data** → legacy T3DB LanguageStrings path (db-kit gFXC/dMSI) is DEAD for FC27. Stage3d codec remains the ONLY path to main-UI strings.
  - Data top-level = only `Win32` folder.
  - **Stage3g patch VERIFIED INSTALLED**: `Data\Win32\superbundlelayout\installpackage_00\en\cas_01.cas` size=330323 (exact patched size), modified 2026-12-28 17:43.

## Update 6 (2026-12-28): pkg03/pkg05 container + FRAME layer CRACKED; codec still unknown

### pkg03/pkg05 = same record container as pkg02 (VERIFIED all 117 files tile to EOF)
- File = [16B header][section1][section2][records...]. Header BE u32s: [0x011006c0][20][word2][1614bb80-ish id]. word2 = section2 start offset (144..604).
- First record at `start` (e.g. #024:372, #025:240, #026:1236): tag48 len12, payload = [header id word][40][??][checksum16] (e.g. `1614bb80 400c772b`). Then tag44 records, final tag45. Records tile EXACTLY to EOF in all 105 pkg03 + 12 pkg05 files.
- Record payload = [BE u32 dstField][frame stream]. dstField: 576 (sparse recs, first 2 per file), 9792 dominant dense, others multiples-ish (13248,15552,19008,16128,17856,2432,10368...), last record arbitrary (e.g. 3051 in #024).

### FRAME layer (inside record stream) — VERIFIED tiling
- Frame header bytes0-1: byte0 = [type:4 (high nibble)][lenHi:4 (low nibble)], byte1 = lenLo. FrameLen = byte1 | (lenHi<<8). Frames tile the record stream EXACTLY (verified #024 recs#1,#2,#3 + #025 recs#1,#2,#3, and frame-count census over all pkg03/05 records).
- Types: 4 = compressed frames (byte0 0x40..0x4f; len<256 when byte0=0x40; len264 example byte0=0x41,lenLo=8). 12 = stored/sparse frames (byte0 0xc9 in samples; len e.g. 2326 = 0x916).
- Type12 frames: exactly 3 per sparse record (228 records) in samples; several records have 1 huge type12 frame. Data after 22B header = sparse binary table (mostly zeros; #024 all-zero, #025 frame0 has 418 nonzero bytes scattered). Header22 examples: `c9 16 00 09 00 10 d6 00 00 03 48 00 00 00 40 00 00 69 00 00 00 08` (#024), `c9 21 00 09 00 1b d4 00 00 03 48 00 00 00 40 59 00 d7 f0 00 00 08` (#025).
- Type4 frames: header = [2B len][pre-varint bytes ending `00 00`][`03 48`][tail]. Pre-field examples: `d6 00 00`, `d6 ff 80 00`, `d4 00 00`, `d4 80 00 00`, `d4 f8 00 00`. Tail4B after `03 48`: `00 00 00 40` (empty/sparse), `30 00 00 05/06/07` (big frames), `28 00 00 41` (len56 frame), `38 00 00 43/44` variants. Empty frames (total 18/19B) end `...00 00 69 00 00 00 08` (variant B: `03 fc ... 00 00 7f 80 00 00 08`).
- Decompressed size per frame: dstField/frames — dense dst9792 records have 51 frames (14664 recs, =>192B/frame) or 17 frames (525 recs, =>576B/frame); sparse dst576: 3 frames (=>192) or 1 frame. dst13248: 69 or 23 frames. So frame decompressed size is 192 or 576 (or variable per header field — TBD; last record #024 dst3051 has 18 frames, neither 192 nor 576 divides cleanly).
- Frame data start candidates: header11/12B (after tail4B) vs header18/19B (after tail11B `...00 08`). Ambiguous; sparse type12 header is 22B (data all-zero in #024 at offset22) supporting longer-header interpretation, but type4 empty frames total only 18B.

### Codec trials on FRAME data (all NEGATIVE, do not rerun as-is)
- Standard codecs (deflate/zlib/gzip/brotli/zstd-frame/lzma-alone/bz2/lz4block@576..9792) on frame data at starts {0,5,6,7,8,11,12,18,19}: NO hits.
- Oodle quanta via /tmp/rawtest2 (Bitknit/LZNA/Kraken6/Mermaid10/Leviathan12) on frame data starts {11,12,18,19} dst192: Kraken-family all ret-1; LZNA asserts (rc-6) or garbage; Bitknit produces garbage (ret=consumed, output noise, some segfaults rc-11). NOT Oodle quanta at these offsets.
- GitHub search: no RimeTtfAsset/FET codec source (VNNCC/FbLocalization = legacy BRT only; majomix/frostbite-localization-tools, gideon-pol/Localicer unchecked, likely legacy).

### Section1/2 (file pre-table, #024 bytes16..372 example)
- Section1 @16..word2: byte regime with frequent c0/c1/c2/c3 bytes (looks like bitstream or LE u16 tokens ending c0-c3).
- Section2 @word2..start: BE u16 tokens mostly 0x0500..0x08ff (len5-8 in high byte?) — still unresolved; dup symbols if parsed (len,sym).
- These tables likely parameterize the frame codec (per-file Huffman/FSE tables) — frame data probably cannot decode without them, OR sparse type12 frames act as dictionary.

### pkg02/pkg09 status
- pkg02 streams do NOT parse as above frames (first byte 0x78/0xf8 = type7/15 with lenHi 8/8 impossible; `03 48` motif ~absent). pkg02 dst960 dominant (960=5x192). pkg02 may be one codec stream per record (no frames) or frames with different header. Unresolved.

### Next steps
1. Pin frame decompressed size: inspect 17-frame vs 51-frame dst9792 records (which files/positions), correlate header tail fields (b0=0x30/0xb3=5..7 etc.) with frameLen -> identify decompressed-size field.
2. Try LZ4/deflate frame decode WITH dictionary (sparse type12 concatenated data as dict; also previous-frame output chaining) at data starts 11/12/18/19, dst 192/576/2304.
3. Build Huffman decoder candidate from section1/2 (test if section2 tokens = code lengths for a 256-symbol alphabet in some packing).
4. Check majomix/frostbite-localization-tools + Localicer repos for Rime-frame awareness.

## Update 7 (2026-12-28): frame-codec trials — ALL standard candidates NEGATIVE (with dict where relevant)

### Frame census (all pkg03/05, 15646 records, NEVER mixed-type within a record)
- type4: 757,725 frames, len 18..511 (len18: 258,778; len19: 258,645 — the two "empty" variants; data frames ~114+).
- type0: 8,974 frames, len 11..351 (typical ~117). Only in files 117 (pkg03), 137, 140 (pkg05) — 17-frame dst9792 records only there (525).
- type12: 684 frames (stored; total-byte1 = 2304 ALWAYS => dataLen 2304 const, headerLen = byte1).
- type8: 6 frames (1167..1355), in file117.
- dst9792 records: type4x51 (=>192B/frame if dst=bytes) or type0x17 (=>576B/frame). Sparse dst576: type12x3. Frame decompressed size still not pinned (192 vs 576 vs 2304; last-record dst3051/18frames fits none cleanly => possibly variable sizes from header fields).
- Header tail (after `03 48`): [b0,00,00,b3] correlates with frameLen bucket: (00,40)->len18-51; (00,43)->114-147; (00/38,44)->146-179; (00/28/38,45)+(30,05)->178-211; (30,06)->210-243; (30,07)->242-271. Buckets ~34B wide, step ~32B. b0 in {00,28,30,38}, b3 in {40,41,43,44,45,05,06,07}.
- Pre-field (byte2..`03 48`): `d60000` x40552, `d6ff8000` x40525 (the two empty variants), `d40000` x15433, `d4f80000` x10542, `d4800000` x3017, `d4fa0000`, `d4f90000`, `d4f88000`, `d4ff8000`... As SLEB128: [86,0],[16342],[84,0],[15444,0],[84,0 noncanon]... (sometimes canonical, sometimes +1 redundant 0x80 group) — or a bitstream. `03 48` vs variant `03 fc` at same position.
- Type12 data (#025 frame0, after header33): sparse entries; nonzero runs include `ffff 0000 ffff` repeats ~28B stride from ~931. #024 type12 data all-zero.

### NEW negatives at FRAME level (do not rerun)
- RefPack CORRECT decoder (ported from refpack-rs source: Short off=(((b&0x60)<<3)|b2)+1 len=((b&0x1C)>>2)+3 lit=b&3; Medium off=(((b2&0x3F)<<8)|b3)+1 len=(b&0x3F)+4 lit=b2>>6; Long off=(((b&0x10)<<12)|(b2<<8)|b3)+1 len=(((b&0xC)<<6)|b4)+5; Literal lit=((b&0x1F)<<2)+4; Stop lit=b&3): all frames/starts{0,2,7,11,12,18,19} x dict{sparse-concat,none} FAIL at cmd1-2 (offset>pos or src exhausted way below dst size). Empty frame stream cannot reach 192B.
- LZ4 block (python lz4, dict=sparse-concat supported) starts{0,2,7,11,12,18,19} dst{192,576,2304}: FAIL/empty.
- Deflate raw + zdict=sparse: garbage zero-runs only (false positives from zero dict).
- Snappy raw (cramjam): FAIL all starts 0..24 (exceptions).
- LZMA1 raw (python, lc/lp/pb subsets, starts where byte==0): FAIL.
- Zstd fake-frame (magic+desc0x00+window0x60+data as blocks; also FCS variants): garbage 111KB run / errors. Block headers at offsets have impossible sizes mostly.
- LZMA2 chunk parse: control at byte2 (0xd4) gives unpacked size 1310721+ impossible.
- Oodle LZNA/Bitknit with dict (/tmp/rawdict, /tmp/rawdict2 modes0/1, starts0/2, dst192/576/2304): Bitknit garbage patterns (ret>>srclen = reads zero pad), LZNA assert/fail.
- Oodle Kraken6/Mermaid10/Leviathan12 with dict (rawdict2 modes2/3/4): ret=-1 all.
- LZO1X C driver (/tmp/lzodriver, kernel lzo1x_decompress_safe.c patched TEST_LB for dict13824): no ret=0 hits any start/dst.
- Deflate dynamic-header parse of section1/2 (starts@0/16/20, LSB): BTYPE!=2 always. Section1/2 is NOT a deflate dynamic header at byte-aligned starts.
- External: FET=FIFA Editor Tool (closed source; RefPack = CAS BigFile, not loc). majomix/frostbite-localization-tools + Localicer: no Rime/frame codec (grep). FrostyToolsuite clone: no FsUITextDatabase/BinaryChunk handling found.

### Drivers/tools built (in /tmp, ephemeral — recipes):
- /tmp/rawdict2 (Oodle quanta 0-4 with dict window), /tmp/lzodriver (LZO1X dict), /tmp/frametry, /tmp/dicttrial2.
- RefPack python decoder (correct, from refpack-rs) — in chat history; re-derive from /tmp/refpack-rs/src/data/control/mod.rs read_* functions if needed.

### Remaining hypotheses / next
1. Custom EA Rime entropy codec (Huffman/FSE/arithmetic + LZ) with per-file tables in section1/2 (custom packing, NOT deflate). Need: identify table format (section1 c0-c3 bitstream regime; section2 BE u16 0x05xx-0x08xx tokens — interp TBD: (len,sym) dups unresolved, maybe two interleaved tables or bit-packed fields).
2. Decompressed-size field in frame header (pre-SLEB and/or tail b0/b3) — pin via correlation with dst/frames across record types (type0 x576 vs type4 x192 vs type12 stored2304).
3. Game binary contains the decoder — would need user exe upload (deferred; user wants no interruptions).
4. pkg02 (dst960, no frames/tables) same codec without framing? pkg02 stream first bytes 0x78/0xf8. If codec identified for pkg03 frames, retry pkg02 records (maybe 1 frame/record with different header byte).

## Update 8 (2026-12-28, Stage3L)

### Codec trials this round (ALL NEGATIVE, do not rerun as-is)
- **LZVN**: cloned Piker-Alpha/LZVN, built C driver `/tmp/lzvndriver` (stub `libkern/OSByteOrder.h` in `/tmp/stublz`). Frames #024/#025 at starts 0-24, dst 192/576/2304 -> 0 hits.
- **Brotli custom dict**: system `/usr/lib/x86_64-linux-gnu/libbrotlidec.so.1.0.9` exports only 29 symbols — NO `BrotliDecoderSetCustomDictionary`. ctypes route dead unless brotli built from source.
- **Bit-shifted deflate/brotli with PARTIAL output** (method fix: `zlib.decompressobj` / `brotli.Decompressor` instead of one-shot, which discards truncated-stream output): dense frames at bit offsets 0-219, pkg02 records at 0-64, E18 at 0-127 -> 0 real hits. The one "hit" family (bitrev deflate producing long runs of one byte) is spurious backref loops.

### Frame structure breakthroughs
- E18/E19 (type4 len18/19) are PURE 127-bit headers: bit-length field F=0, output generated from header fields alone (sparse descriptor). 257,727x E18 / 257,594x E19 dominant; only 13 distinct variants each.
- **Entropy start located**: rem = total_payload_bits - F clusters in [127,134] (moff5) / [135,142] (moff6) over ~14k frames -> entropy starts at bit 127 (moff5) / 135 (moff6) from byte2 (LSB-first), pad 0-7 bits at end. (Ambiguity: start=128 with F=bits+1 also fits; bit127 vs bit128 start both tried with standard codecs, negative.)
- **F field**: `((byte[mi+5]&0x1f)<<8)|byte[mi+6]` where mi = offset of `03 48` motif; approximates entropy bit count. Bits69-71 between F-hi and F-lo are a 3-bit flag field (byte10 pattern 0x40|v: flags=`010`; byte10=0x05: flags=0).
- **Variant field B duplicated**: byte7>>3 == byte14&7 in {0,5,6,7} across all E18 variants and dense frames. Plus flags at bit1 (d6/d4), bit70, bit103, bit123; byte13 in {0x69,0x7f,...}; byte6 in {0x48,0xfc}.
- E18 at record frame indices ==1,2 mod 6; E19 at ==4,5 mod 6 (sparse template records).
- **Big frames (>271B) are a different regime**: no `03 48` motif at ANY bit offset, byte2 always d4, entropy-like bytes from byte3 (zero-frac 0.00). Rare (5 frames in 6 files). F-field formula does not apply. Suggests token bitstream where header tokens vary; the fixed-offset F field is an artifact of sparse frames' fixed token prefix.

### Sections (file header @0: magic 011006c0, w4=20, w8=sec2off, const 1614bb80, field5 @16 echoed in 0x48 record payload)
- sec1 @20..w8-1: bitstream, zero-heavy. NOT deflate (only spurious 152-zero decode at @20 shift0), NOT gamma codes (parses consume bits but counts/max meaningless: #025 ~430 vals max274; #026 ~1900 max1050), NOT nibble code-lengths (Kraft ~19). Format still unknown. Sizes scale with records (~15-19 bits/record) — possibly per-record bit-packed params or FSE-compressed table.
- sec2 (u16 BE tokens 0x22b..0x9eb, count = type4-records - 1): per-record params aligned at shift 0 (corr 0.945 with record len, 0.952 with sumbl). NOT checksums: sum&fff/crc32&fff/adler&fff/xor/sumu16 all 0-1 exact matches of 315. Token formula unknown (content-derived; may need decoded data). Possibly coder init/final states. PARKED — may be skippable for decoding.
- en02/pkg02 files tile records from offset 0 (no sections): [0x48 len12][0x44 dst records][0x45]. Sumdst(en02)=7,075,813 (23 files, 7432 recs). Streams start 0x78/0xf8 (7-bit common prefix) — same custom codec, no framing.
- en03 sumdst=128,095,900 (dst semantics may overstate true output; do not trust as DB size).

### eafc-db-kit template (KNOWN PLAINTEXT asset)
- Cloned ViniMacacari/eafc-db-kit, `npm install --ignore-engines && npm run build` OK (node v22).
- `templates/FC 27/loc/eng_us.db` (8,537,808B, legacy DB format): parsed via `readEaFile({version:'FC 27',database:'localization'})` -> LanguageStrings1 65,535 + LanguageStrings2 50,308 = **115,843 strings**. Saved `work/fc27_loc/template_eng_us_corpus.json` (hashid/sourcetext/stringid). Overlap: 688/811 en00 strings verbatim in template.
- Kit can also WRITE .db (`writeEaFile`/`serializeEaFile`) — round-trip verified.

### Stage3L marker test (awaiting user PC verdict)
- Built marker DB: 392 records' sourcetext (Close/Save/Settings/Cancel/Play/Quit/OK/Yes/No/Continue/Exit/Options/Help/Menu/Load/Team/Player/Club/Next/Done/Confirm/Delete/Edit/Remove/Add/Search/Filter/Sort exact matches) -> 'Z'*len. Output 7,505,808B.
- Zip `FC27_Stage3L_DbMarkerTest.zip` 5,523,489B sha256 `ac1280c7...` uploaded to Dropbox `/Games/FC 27/` id `id:nMUUWxQPPxsAAAAAAAAUMw`; link https://www.dropbox.com/scl/fi/uqdlyf5x6y2iml9v1h1o1/FC27_Stage3L_DbMarkerTest.zip?rlkey=vfwjmzkj4cr8f1mtyb1dw4hgx&dl=0
- Test: user creates `Data\loc\`, copies eng_us.db, launches game (Settings/Pause screens) — ZZZZZ visible? Also retests Stage3g Edit Player in same run. If .db loads -> Persianize template DB (115k strings; mass translation needed) bypassing Rime codec. If not -> codec RE continues (section1 format + frame bitstream grammar; corpus now available for validation).

### Open threads
1. User PC verdicts: (a) Stage3g Edit Player render, (b) Stage3L .db marker.
2. Section1 format identification (per-file entropy table? FSE weights? per-record params?).
3. Frame bitstream token grammar (127-bit header fields: prefield varint/unary, B-duplication, pair field bytes13-14).
4. Brotli-from-source custom-dict test (low priority; all dict trials negative so far).

### Update 9 (2026-12-29): Stage3L FAILED + remaining codec trials negative
- **User PC verdicts: Stage3L marker NEGATIVE (no ZZZZZ) AND Stage3g Edit Player Persian NEGATIVE.** Loose `Data\loc\eng_us.db` is NOT loaded (install has zero .db under Data) — legacy .db bypass route DEAD. Stage3g en00/G1/G2 patch does not drive Edit Player UI. **Rime/custom codec RE is now the only identified path** to main-UI Persianization.
- Corpus static Huffman (package-merge lengths clamped to 15 from template byte freqs, canonical codes, 3 orders × MSB/LSB) on pkg02 rec0: gibberish (words=0; Kraft repair ended invalid at 1.125, but output structure is noise regardless). NEGATIVE.
- LZMA1 raw, all lc/lp/pb (lc+lp<=4), pkg02 rec0 continuous feed: 0 outputs >=100B. NEGATIVE.
- NFSToolHB (Punpude) cloned: only legacy 0x39000 BinaryChunk/HistogramChunk export/import; no Rime frame codec. NEGATIVE lead.
- Sec1 unary-coded code-length parse (both polarities, +0/+1): Kraft sums 23-131 across 256 values — wildly invalid. NEGATIVE.
- Brotli built from source with gcc (no cmake in sandbox; /tmp/libbrotlidec.so): `BrotliDecoderAttachDictionary` (type 0 = raw) IS exported. Dicts tested (none / file sec1+sec2 / 256K template corpus / 64K zeros) on dense frames at bit starts 127/128/120/136 + pkg02 rec0: 0 hits. NEGATIVE.
- Reverse transforms (full bit-reverse, byte-reverse, full-reverse) × deflate+brotli on 3 dense frames + pkg02 rec0: 0 hits. NEGATIVE.
- Deflate bit-shift sweep (LSB+MSB) pkg02 rec0 (78B stream) and dense frame0: 0 hits (others earlier did full 0-219 sweeps). NEGATIVE.
- Open threads unchanged: sec1 format, frame bitstream grammar (127-bit header + entropy coding). Next ideas queued: identify sec1 via known-plaintext correlation against corpus record boundaries; 127-bit header field semantics; check whether 51-frame tiling per dst9792 record maps to fixed-size slices of one stream.

### Update 10 (2026-12-29 cont.): frame-header field map, type0 frames, pkg09 census, decoder sweep #2 all negative
- **Type4 chunk pairing is EXACT**: dst9792 records = 17 chunks; chunk = [data frame][hdr-pair 18/19B x2, byte-identical]. Pair len 18 <=> data moff5, 19 <=> moff6 (3559/3558, 100%). Pair frames are the constant template (`4012d6...`/`4013d6ff80...`) — they carry NO per-chunk info (~15/7808 exceptions census-wide). dst10944 rec = 19 chunks => **block size 576 output bytes** (dst = nChunks*576, last chunk may be partial: dst3051=5*576+171). No outlen field found in header (window sum==dst scan over P80-126: 0 hits; s=33 w10 window reads 576/577 = motif bits).
- **Type4 header fields (moff5 payload bits)**: P0-7 = d4(data)/d6(pair); P8-29 = 0; P30-31 = 11; P32-39 = 0x48 (const `0348`=840 across ALL frames); P40-47 byte5 in {00,28,30,38} (field f3 = bits42-44 in {0,5,6,7}); P48-64 = 0; P65 flag f65; P66-67 = 0; P68-79 = F (12-bit entropy bit-length, pad bits 0-7 uniform confirms); P80-126 = 47 bits of structured fields (const bits P80=0,P89=1,P90=0,P97~1,P125=0; many biased bits; not entropy). **f3=6 <=> f65=0 exactly** (457 cases); f3=6 frames are bigger (meanLen 217 vs 129, meanF 1588 vs 887). corr(P42,F)=0.65. P80-126 fields correlate only weakly with F (<=0.54). No field == outlen.
- **Type0 frames (files 117 pkg03, 137/140 pkg05 only)**: dst9792 rec = 17 type0 frames, NO pairs. Payload byte0 = 0xdc always. Short frames: 445x 9B payloads, 2 dominant variants `dc0000034800000040` / `dcf800003480000004` (8 variants total; motif `0348` in 173/408 sampled). LONG frames: payload bits 8+ all entropy-like (only bit9 biased '~'); **no F-field window** (agr vs (len-9)*8: none >0.5), no sum==9792 window. Entropy likely starts byte1 (or header is 9B with varint fields).
- **Type8/12 frames**: ~22B headers `[00 09][00 XX][dc|d6 template...0348...0040...69/7f...08]`; bodies are coded sparse data (type12 in dst576 recs: 3x2326B frames, bodies mostly ZERO; #025 one body has 416 nonzero sparse bytes — NOT plaintext). Type8 "UTF-16 runs" were false positives on entropy bytes.
- **pkg09 is FRAMELESS like pkg02** (records tile from 0): 1177 tag44, dst960 x1167, stream avg 257B (min177/max426). pkg02: 7432 tag44 dst960 x7161 + dst648 x133, stream avg 128B. Shortest pkg02 streams: `f8fffe` (3B) for dst648/855 records.
- Template corpus: LS1 65535 recs = 5,303,740B (st\0sid\0), LS2 50308 = 4,050,949B; combined 9.35MB vs pkg02+09 dst-sum ~8.3MB — content/order NOT proven identical (encode-compare lcp=0 inconclusive).
- **Decoder sweep #2 (all NEGATIVE)**: type4 entropy@bit127/80: deflate raw (MSB/LSB entry x pack, +-zdict=sec) 0 hits; LZMA1 grid@byte15/16 0; byte range decoder (uni/corpus, TOT 4096/16384/65536) 0; WNC bit-arithmetic (same inits) 0; static corpus Huffman@bit127 0 (2 false positives). Type0: deflate/brotli@bit0, deflate@byte9, range@byte0/9, deflate+LZMA@byte1 — 0. pkg02/09 typical streams: deflate/brotli/LZMA/range@byte1 — 0. **Constant-plaintext encode-compare** (648/576/960 x 0x00, 648 x 0x20) with deflate/brotli/lzma/zstd/lz4/snappy/WNC-arith encoders vs targets `f8fffe`, type0 short variants: 0 bit-substring hits. => entropy contains LZ tokens (literal-byte decoders cannot work); shorts are probably header-only frames (H2), not entropy of constant pt.
- GitHub search round: FsUITextDatabase code hits = BF4_EBX legacy offsets only; no BF2042/Rime loc decoder found.
- **Next steps**: (1) rebuild ooz, retest Oodle raw variants (Kraken/Mermaid/Leviathan/Bitknit/LZNA) on EXACT entropy segments bits[127:127+F] both bit orders (prior Oodle tests may have missed bit127 start); (2) FGK adaptive Huffman on type0@byte1 + pkg02@bit8 (type0 ratio 3.8x could be Huffman-only over UTF-16LE); (3) parse P80-126 fields via neighbor-frame correlations; (4) sec1/sec2 exact formulas; (5) exe upload remains the decisive shortcut if user reconsiders.

### Update 11 (2026-12-29 cont.): Oodle (official oo2core 2.9 lib) NEGATIVE on all segment wrappings
- Downloaded `liboo2corelinux64.so.9` (Fortniteleakjp/oo2core_9_Linux via contents API). Signatures/enums from Smithbox `Oodle29.cs`+`Oodle.cs` (OodleLZ_Decompress 14-arg form, FuzzSafe_Yes=1, CheckCRC_No=0, Verbosity_None=0, ThreadPhaseAll=3; CompressOptions_GetDefault). **Round-trip validated**: Kraken/Leviathan/Mermaid/Selkie compress+decompress OK.
- EA segments ALL rejected ("not a valid Oodle stream"): type4 entropy bits[127:127+F] repacked MSB+LSB (moff5), bits[135:...] (moff6), payload[16:]/[17:], whole payload; type0 payload[0:]/[1:]/[9:]; pkg02 whole/[1:] + `f8fffe` streams (rawlen 576/960/4096, 648 for tiny). => Not standard OodleLZ. Residual gap: BitKnit/LZNA legacy decompress unavailable in this lib build ("Legacy LZ Vtable not installed").
- User asked "من چ کنم؟" again => re-gave simple exe-upload steps (decisive shortcut); codec RE continues regardless.
