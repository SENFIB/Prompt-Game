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
