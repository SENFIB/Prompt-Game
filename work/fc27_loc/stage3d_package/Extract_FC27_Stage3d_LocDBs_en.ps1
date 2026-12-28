#Requires -Version 5.1
<#
.SYNOPSIS
  Extracts exactly 141 assets from local EA SPORTS FC 27 CAS archives.

.DESCRIPTION
  - Reads the embedded, verified slice table: (TOC file, bundle, chunk, archive, offset, stored size).
  - Locates the FC 27 Data folder (folder containing layout.toc and Win32) without editing the game:
      1) -DataRoot parameter, 2) FC27_DATA_ROOT env var, 3) script/current folder ancestors,
      4) Steam libraries discovered from the registry + libraryfolders.vdf (verified by layout.toc),
      5) a bounded scan of 'Games' and 'EA Games' folders at the root of fixed drives (verified by layout.toc),
      6) one manual prompt as fallback (paste only the Data folder path, drag the folder,
         or even paste a whole RUN_EXTRACT.bat command line - the path is extracted from it).
  - Parses and validates the local layout.toc (Frostbite native DB) and resolves
    chunk -> archive directory from it at runtime. Nothing is guessed.
  - Preflight: every archive must exist and every offset+size must fit inside its archive.
    If preflight fails, extraction does NOT start and no ZIP is produced.
  - Extraction: read-only access to CAS files; slices are written only to the output folder.
    A size mismatch deletes the partial slice, stops the run, and no ZIP is produced.
  - On full success (141/141 verified) writes CSV/TXT reports and FC27_Stage3d_LocDBs_en.zip.

  No game file is modified. No DLL or extra dependency is required (Windows PowerShell 5.1+).
  Optional: -PreflightOnly validates everything without extracting.
#>
param(
    [string]$DataRoot = '',
    [string]$OutputRoot = '',
    [switch]$PreflightOnly
)

$ErrorActionPreference = 'Stop'
$script:ExtractorVersion = '1.3'

# --------------------------------------------------------------------------------------------
# Embedded verified slice table (generated from the supplied TOC files; see README_FA.txt)
# --------------------------------------------------------------------------------------------
$script:SliceDataJson = @'
[
 {
  "Toc": "en02.toc",
  "Bundle": "loc/en02_291c22d6",
  "ChunkHex": "0x873e08c7",
  "ChunkDec": 2268989639,
  "Archive": 1,
  "Offset": 535940,
  "Size": 18684,
  "ExpectedDir": "superbundlelayout/installpackage_02/en"
 },
 {
  "Toc": "en02.toc",
  "Bundle": "loc/en02_3a5d4d27",
  "ChunkHex": "0x873e08c7",
  "ChunkDec": 2268989639,
  "Archive": 1,
  "Offset": 554624,
  "Size": 37724,
  "ExpectedDir": "superbundlelayout/installpackage_02/en"
 },
 {
  "Toc": "en02.toc",
  "Bundle": "loc/en02_d68cfec3",
  "ChunkHex": "0x873e08c7",
  "ChunkDec": 2268989639,
  "Archive": 1,
  "Offset": 31352,
  "Size": 33600,
  "ExpectedDir": "superbundlelayout/installpackage_02/en"
 },
 {
  "Toc": "en02.toc",
  "Bundle": "loc/en02_7bc070a8",
  "ChunkHex": "0x873e08c7",
  "ChunkDec": 2268989639,
  "Archive": 1,
  "Offset": 639340,
  "Size": 25008,
  "ExpectedDir": "superbundlelayout/installpackage_02/en"
 },
 {
  "Toc": "en02.toc",
  "Bundle": "loc/en02_2f4dbd0e",
  "ChunkHex": "0x873e08c7",
  "ChunkDec": 2268989639,
  "Archive": 1,
  "Offset": 0,
  "Size": 31352,
  "ExpectedDir": "superbundlelayout/installpackage_02/en"
 },
 {
  "Toc": "en02.toc",
  "Bundle": "loc/en02_860c726c",
  "ChunkHex": "0x873e08c7",
  "ChunkDec": 2268989639,
  "Archive": 1,
  "Offset": 932156,
  "Size": 53212,
  "ExpectedDir": "superbundlelayout/installpackage_02/en"
 },
 {
  "Toc": "en02.toc",
  "Bundle": "loc/en02_8b970d5c",
  "ChunkHex": "0x873e08c7",
  "ChunkDec": 2268989639,
  "Archive": 1,
  "Offset": 664348,
  "Size": 113972,
  "ExpectedDir": "superbundlelayout/installpackage_02/en"
 },
 {
  "Toc": "en02.toc",
  "Bundle": "loc/en02_162918d0",
  "ChunkHex": "0x873e08c7",
  "ChunkDec": 2268989639,
  "Archive": 1,
  "Offset": 985368,
  "Size": 28772,
  "ExpectedDir": "superbundlelayout/installpackage_02/en"
 },
 {
  "Toc": "en02.toc",
  "Bundle": "loc/en02_38de4302",
  "ChunkHex": "0x873e08c7",
  "ChunkDec": 2268989639,
  "Archive": 1,
  "Offset": 778320,
  "Size": 24840,
  "ExpectedDir": "superbundlelayout/installpackage_02/en"
 },
 {
  "Toc": "en02.toc",
  "Bundle": "loc/en02_357cd6c9",
  "ChunkHex": "0x873e08c7",
  "ChunkDec": 2268989639,
  "Archive": 1,
  "Offset": 592348,
  "Size": 20740,
  "ExpectedDir": "superbundlelayout/installpackage_02/en"
 },
 {
  "Toc": "en02.toc",
  "Bundle": "loc/en02_af854a4a",
  "ChunkHex": "0x873e08c7",
  "ChunkDec": 2268989639,
  "Archive": 1,
  "Offset": 803160,
  "Size": 67504,
  "ExpectedDir": "superbundlelayout/installpackage_02/en"
 },
 {
  "Toc": "en02.toc",
  "Bundle": "loc/en02_c476d074",
  "ChunkHex": "0x873e08c7",
  "ChunkDec": 2268989639,
  "Archive": 1,
  "Offset": 331336,
  "Size": 16016,
  "ExpectedDir": "superbundlelayout/installpackage_02/en"
 },
 {
  "Toc": "en02.toc",
  "Bundle": "loc/en02_3cc606e0",
  "ChunkHex": "0x873e08c7",
  "ChunkDec": 2268989639,
  "Archive": 1,
  "Offset": 870664,
  "Size": 61492,
  "ExpectedDir": "superbundlelayout/installpackage_02/en"
 },
 {
  "Toc": "en02.toc",
  "Bundle": "loc/en02_b189154d",
  "ChunkHex": "0x873e08c7",
  "ChunkDec": 2268989639,
  "Archive": 1,
  "Offset": 479280,
  "Size": 26248,
  "ExpectedDir": "superbundlelayout/installpackage_02/en"
 },
 {
  "Toc": "en02.toc",
  "Bundle": "loc/en02_ab17d3cd",
  "ChunkHex": "0x873e08c7",
  "ChunkDec": 2268989639,
  "Archive": 1,
  "Offset": 64952,
  "Size": 48064,
  "ExpectedDir": "superbundlelayout/installpackage_02/en"
 },
 {
  "Toc": "en02.toc",
  "Bundle": "loc/en02_4d4ebae5",
  "ChunkHex": "0x873e08c7",
  "ChunkDec": 2268989639,
  "Archive": 1,
  "Offset": 302184,
  "Size": 29152,
  "ExpectedDir": "superbundlelayout/installpackage_02/en"
 },
 {
  "Toc": "en02.toc",
  "Bundle": "loc/en02_ae13ff0e",
  "ChunkHex": "0x873e08c7",
  "ChunkDec": 2268989639,
  "Archive": 1,
  "Offset": 443948,
  "Size": 35332,
  "ExpectedDir": "superbundlelayout/installpackage_02/en"
 },
 {
  "Toc": "en02.toc",
  "Bundle": "loc/en02_c6223ba9",
  "ChunkHex": "0x873e08c7",
  "ChunkDec": 2268989639,
  "Archive": 1,
  "Offset": 200136,
  "Size": 102048,
  "ExpectedDir": "superbundlelayout/installpackage_02/en"
 },
 {
  "Toc": "en02.toc",
  "Bundle": "loc/en02_1776e784",
  "ChunkHex": "0x873e08c7",
  "ChunkDec": 2268989639,
  "Archive": 1,
  "Offset": 347352,
  "Size": 48500,
  "ExpectedDir": "superbundlelayout/installpackage_02/en"
 },
 {
  "Toc": "en02.toc",
  "Bundle": "loc/en02_d7d5de4b",
  "ChunkHex": "0x873e08c7",
  "ChunkDec": 2268989639,
  "Archive": 1,
  "Offset": 505528,
  "Size": 30412,
  "ExpectedDir": "superbundlelayout/installpackage_02/en"
 },
 {
  "Toc": "en02.toc",
  "Bundle": "loc/en02_2124e12a",
  "ChunkHex": "0x873e08c7",
  "ChunkDec": 2268989639,
  "Archive": 1,
  "Offset": 113016,
  "Size": 87120,
  "ExpectedDir": "superbundlelayout/installpackage_02/en"
 },
 {
  "Toc": "en02.toc",
  "Bundle": "loc/en02_fe798ddf",
  "ChunkHex": "0x873e08c7",
  "ChunkDec": 2268989639,
  "Archive": 1,
  "Offset": 613088,
  "Size": 26252,
  "ExpectedDir": "superbundlelayout/installpackage_02/en"
 },
 {
  "Toc": "en02.toc",
  "Bundle": "loc/en02_838d9500",
  "ChunkHex": "0x873e08c7",
  "ChunkDec": 2268989639,
  "Archive": 1,
  "Offset": 395852,
  "Size": 48096,
  "ExpectedDir": "superbundlelayout/installpackage_02/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_dbb56185",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 15251748,
  "Size": 264700,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_5c4e2960",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 11500684,
  "Size": 157500,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_8d0ce06c",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 18643064,
  "Size": 937244,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_e574227b",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 23736696,
  "Size": 156484,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_ee9c9dc3",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 30062312,
  "Size": 514600,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_efc076cd",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 30576912,
  "Size": 539232,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_c5284fcf",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 2331392,
  "Size": 390576,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_21975dd6",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 15979648,
  "Size": 1756196,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_23dd4e8c",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 25727684,
  "Size": 248028,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_3344207f",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 21893336,
  "Size": 604600,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_235516c5",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 27048284,
  "Size": 277428,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_c385ac67",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 11971560,
  "Size": 644168,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_987e2dea",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 22497936,
  "Size": 335516,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_2cc76868",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 39396424,
  "Size": 148612,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_9af3a613",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 36469424,
  "Size": 179360,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_5f700877",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 18357316,
  "Size": 285748,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_a117aaaf",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 10550104,
  "Size": 500744,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_fbccb633",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 0,
  "Size": 605688,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_4d7fead4",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 12615728,
  "Size": 316564,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_ee22b723",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 26371092,
  "Size": 491476,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_fb98c5a2",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 29016116,
  "Size": 212108,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_3fb1aeda",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 11658184,
  "Size": 313376,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_19ffa973",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 6711544,
  "Size": 393240,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_fe94d074",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 29384160,
  "Size": 211644,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_9d3289a4",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 33840172,
  "Size": 563868,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_70517ef5",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 4753356,
  "Size": 369896,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_9ad4bc7f",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 2160488,
  "Size": 170904,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_9d6d3e50",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 25370320,
  "Size": 357364,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_9a6e3963",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 36648784,
  "Size": 396896,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_f8289e35",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 7874188,
  "Size": 165584,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_0031405d",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 6057084,
  "Size": 468520,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_66eb3efc",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 39690592,
  "Size": 904924,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_2ab56d2a",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 40595516,
  "Size": 431740,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_7a77880c",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 4557856,
  "Size": 195500,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_ababcda1",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 25975712,
  "Size": 395380,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_1acb2a72",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 29833784,
  "Size": 228528,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_a181899f",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 8761172,
  "Size": 168224,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_f7fd9ad7",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 39545036,
  "Size": 145556,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_44def5fd",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 21641624,
  "Size": 251712,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_38dabe9c",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 28600492,
  "Size": 80072,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_150457c1",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 15076348,
  "Size": 175400,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_061e3335",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 35278176,
  "Size": 218108,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_758c2e44",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 5123252,
  "Size": 574800,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_24e877ed",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 20559464,
  "Size": 433796,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_1597cfa7",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 26862568,
  "Size": 185716,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_11b36d31",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 1703180,
  "Size": 457308,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_3fff9966",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 11050848,
  "Size": 212264,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_3ab76f50",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 27325712,
  "Size": 598652,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_884d3e9f",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 14313528,
  "Size": 235732,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_93ddf7fb",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 7623192,
  "Size": 250996,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_5a79b691",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 33551120,
  "Size": 289052,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_5d11472b",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 35715564,
  "Size": 231236,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_d13fb862",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 20352236,
  "Size": 207228,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_f69e997b",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 29228224,
  "Size": 155936,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_51626081",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 28680564,
  "Size": 335552,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_33584af9",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 34835380,
  "Size": 442796,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_7fe0ddca",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 3794848,
  "Size": 320276,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_3afef3d9",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 605688,
  "Size": 179836,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_0c1bebee",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 3424312,
  "Size": 370536,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_23a13c95",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 20993260,
  "Size": 648364,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_59be3ff5",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 4115124,
  "Size": 442732,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_0dd9a16a",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 25020620,
  "Size": 349700,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_8b132f08",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 13341056,
  "Size": 972472,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_ba7b8f54",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 975976,
  "Size": 382768,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_cc3bdf21",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 2970604,
  "Size": 453708,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_59c456fa",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 17735844,
  "Size": 621472,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_b5fa0ba3",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 7104784,
  "Size": 518408,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_9fe0040d",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 24717480,
  "Size": 303140,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_32f94875",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 1358744,
  "Size": 344436,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_0747c7fa",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 8039772,
  "Size": 238840,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_6a8a515d",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 34404040,
  "Size": 286784,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_23a3fa8f",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 9611912,
  "Size": 496036,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_950de74d",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 8278612,
  "Size": 482560,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_13b74288",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 35946800,
  "Size": 204428,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_4fea776e",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 11263112,
  "Size": 237572,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_96c94e17",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 19580308,
  "Size": 538780,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_eeb9f30d",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 31116144,
  "Size": 2058792,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_ea9d9524",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 38604296,
  "Size": 792128,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_81aa23fe",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 28206136,
  "Size": 394356,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_1f034ce8",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 34690824,
  "Size": 144556,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_7bddd560",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 14549260,
  "Size": 202284,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_2269fc1e",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 10107948,
  "Size": 215360,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_5876adae",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 8929396,
  "Size": 682516,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_e4b0a30c",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 20119088,
  "Size": 233148,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_5f0e1d5d",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 36151228,
  "Size": 318196,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_4a76a7a6",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 37045680,
  "Size": 303160,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_72474154",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 35496284,
  "Size": 219280,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_ddfe94fb",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 14751544,
  "Size": 324804,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_1eb56724",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 2721968,
  "Size": 248636,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_73487bab",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 38227228,
  "Size": 377068,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_17dc0864",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 33174936,
  "Size": 164688,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_6dfe2fc5",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 6525604,
  "Size": 185940,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_142cbc56",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 785524,
  "Size": 190452,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_888ee6d6",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 10323308,
  "Size": 226796,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_0323f78c",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 29595804,
  "Size": 237980,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_2dbcbbf4",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 37761828,
  "Size": 465400,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_6b9337b5",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 22833452,
  "Size": 903244,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_15bbb6f4",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 27924364,
  "Size": 281772,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_9df88559",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 12932292,
  "Size": 408764,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_091d8571",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 15669572,
  "Size": 310076,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_97f570e8",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 37348840,
  "Size": 412988,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_9c9c280e",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 33339624,
  "Size": 211496,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_bad46c81",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 15516448,
  "Size": 153124,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_04da6fa2",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 5698052,
  "Size": 359032,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en03.toc",
  "Bundle": "loc/en03_0c318bf4",
  "ChunkHex": "0x873c84a6",
  "ChunkDec": 2268890278,
  "Archive": 1,
  "Offset": 23893180,
  "Size": 824300,
  "ExpectedDir": "superbundlelayout/installpackage_03/en"
 },
 {
  "Toc": "en05.toc",
  "Bundle": "loc/en05_837cbd4d",
  "ChunkHex": "0x873d8de0",
  "ChunkDec": 2268958176,
  "Archive": 1,
  "Offset": 4232748,
  "Size": 378372,
  "ExpectedDir": "superbundlelayout/installpackage_05/en"
 },
 {
  "Toc": "en05.toc",
  "Bundle": "loc/en05_96d476dc",
  "ChunkHex": "0x873d8de0",
  "ChunkDec": 2268958176,
  "Archive": 1,
  "Offset": 0,
  "Size": 364232,
  "ExpectedDir": "superbundlelayout/installpackage_05/en"
 },
 {
  "Toc": "en05.toc",
  "Bundle": "loc/en05_9e5e598c",
  "ChunkHex": "0x873d8de0",
  "ChunkDec": 2268958176,
  "Archive": 1,
  "Offset": 5553208,
  "Size": 316088,
  "ExpectedDir": "superbundlelayout/installpackage_05/en"
 },
 {
  "Toc": "en05.toc",
  "Bundle": "loc/en05_d8aa70a5",
  "ChunkHex": "0x873d8de0",
  "ChunkDec": 2268958176,
  "Archive": 1,
  "Offset": 1412860,
  "Size": 311232,
  "ExpectedDir": "superbundlelayout/installpackage_05/en"
 },
 {
  "Toc": "en05.toc",
  "Bundle": "loc/en05_e31ef5c2",
  "ChunkHex": "0x873d8de0",
  "ChunkDec": 2268958176,
  "Archive": 1,
  "Offset": 4611120,
  "Size": 373824,
  "ExpectedDir": "superbundlelayout/installpackage_05/en"
 },
 {
  "Toc": "en05.toc",
  "Bundle": "loc/en05_ca08c3c5",
  "ChunkHex": "0x873d8de0",
  "ChunkDec": 2268958176,
  "Archive": 1,
  "Offset": 2386736,
  "Size": 995512,
  "ExpectedDir": "superbundlelayout/installpackage_05/en"
 },
 {
  "Toc": "en05.toc",
  "Bundle": "loc/en05_35749d94",
  "ChunkHex": "0x873d8de0",
  "ChunkDec": 2268958176,
  "Archive": 1,
  "Offset": 364232,
  "Size": 1048628,
  "ExpectedDir": "superbundlelayout/installpackage_05/en"
 },
 {
  "Toc": "en05.toc",
  "Bundle": "loc/en05_34074568",
  "ChunkHex": "0x873d8de0",
  "ChunkDec": 2268958176,
  "Archive": 1,
  "Offset": 2037160,
  "Size": 349576,
  "ExpectedDir": "superbundlelayout/installpackage_05/en"
 },
 {
  "Toc": "en05.toc",
  "Bundle": "loc/en05_60e2d5f4",
  "ChunkHex": "0x873d8de0",
  "ChunkDec": 2268958176,
  "Archive": 1,
  "Offset": 4984944,
  "Size": 568264,
  "ExpectedDir": "superbundlelayout/installpackage_05/en"
 },
 {
  "Toc": "en05.toc",
  "Bundle": "loc/en05_7be46805",
  "ChunkHex": "0x873d8de0",
  "ChunkDec": 2268958176,
  "Archive": 1,
  "Offset": 5869296,
  "Size": 903668,
  "ExpectedDir": "superbundlelayout/installpackage_05/en"
 },
 {
  "Toc": "en05.toc",
  "Bundle": "loc/en05_f9907ce6",
  "ChunkHex": "0x873d8de0",
  "ChunkDec": 2268958176,
  "Archive": 1,
  "Offset": 3382248,
  "Size": 850500,
  "ExpectedDir": "superbundlelayout/installpackage_05/en"
 },
 {
  "Toc": "en05.toc",
  "Bundle": "loc/en05_4f772bca",
  "ChunkHex": "0x873d8de0",
  "ChunkDec": 2268958176,
  "Archive": 1,
  "Offset": 1724092,
  "Size": 313068,
  "ExpectedDir": "superbundlelayout/installpackage_05/en"
 },
 {
  "Toc": "en09.toc",
  "Bundle": "loc/en09_8eac95dd",
  "ChunkHex": "0x873f9c6c",
  "ChunkDec": 2269092972,
  "Archive": 1,
  "Offset": 0,
  "Size": 312308,
  "ExpectedDir": "superbundlelayout/installpackage_09/en"
 }
]
'@

# Frostbite native DB state (used by the layout.toc parser below)
$script:DbData = $null
$script:DbPos = 0

function Write-Step {
    param([string]$Message)
    Write-Host "==> $Message" -ForegroundColor Cyan
}

function Write-Ok {
    param([string]$Message)
    Write-Host "[OK] $Message" -ForegroundColor Green
}

function Write-FailLine {
    param([string]$Message)
    Write-Host "[FAIL] $Message" -ForegroundColor Red
}

# --------------------------------------------------------------------------------------------
# Data-root discovery
# --------------------------------------------------------------------------------------------
function Resolve-DataRootCandidate {
    param([string]$Candidate)
    if ([string]::IsNullOrWhiteSpace($Candidate)) { return $null }
    $Candidate = $Candidate.Trim().Trim('"').Trim()
    if ($Candidate -match '(?i)-DataRoot\s+(.+)$') {
        $rest = $Matches[1].Trim()
        if ($rest.StartsWith('"')) {
            $endQuote = $rest.IndexOf('"', 1)
            if ($endQuote -gt 0) { $rest = $rest.Substring(1, $endQuote - 1) }
        } else {
            $rest = ($rest -replace '\s+-(PreflightOnly|OutputRoot)(\s.*)?$', '').Trim()
        }
        $Candidate = $rest.Trim().Trim('"').Trim()
    }
    $full = $null
    try { $full = [System.IO.Path]::GetFullPath($Candidate) } catch { return $null }
    if (Test-Path -LiteralPath $full -PathType Leaf) {
        if ([System.IO.Path]::GetFileName($full) -ieq 'layout.toc') {
            $full = [System.IO.Path]::GetDirectoryName($full)
        } else { return $null }
    }
    foreach ($sub in @($full, (Join-Path $full 'Data'))) {
        $layoutPath = Join-Path $sub 'layout.toc'
        $win32Path  = Join-Path $sub 'Win32'
        if ((Test-Path -LiteralPath $layoutPath -PathType Leaf) -and (Test-Path -LiteralPath $win32Path -PathType Container)) {
            return $sub
        }
    }
    return $null
}

function Get-SteamLibraryPaths {
    $roots = New-Object System.Collections.ArrayList
    $regProps = @(
        @{ Path = 'HKCU:\Software\Valve\Steam'; Name = 'SteamPath' },
        @{ Path = 'HKLM:\SOFTWARE\WOW6432Node\Valve\Steam'; Name = 'InstallPath' },
        @{ Path = 'HKLM:\SOFTWARE\Valve\Steam'; Name = 'InstallPath' }
    )
    foreach ($rp in $regProps) {
        try {
            $val = (Get-ItemProperty -Path $rp.Path -Name $rp.Name -ErrorAction Stop).($rp.Name)
            if ($val -and -not $roots.Contains([string]$val)) { [void]$roots.Add([string]$val) }
        } catch { }
    }
    $libraries = New-Object System.Collections.ArrayList
    foreach ($steamRoot in @($roots)) {
        if (-not $libraries.Contains($steamRoot)) { [void]$libraries.Add($steamRoot) }
        $vdf = Join-Path (Join-Path $steamRoot 'config') 'libraryfolders.vdf'
        if (Test-Path -LiteralPath $vdf -PathType Leaf) {
            try {
                $raw = [System.IO.File]::ReadAllText($vdf)
                foreach ($m in [regex]::Matches($raw, '"path"\s+"([^"]+)"')) {
                    $lib = $m.Groups[1].Value.Replace('\\', '\')
                    if (-not $libraries.Contains($lib)) { [void]$libraries.Add($lib) }
                }
            } catch { }
        }
    }
    return @($libraries)
}

function Find-DataRootInSteamLibraries {
    foreach ($lib in @(Get-SteamLibraryPaths)) {
        $steamapps = Join-Path $lib 'steamapps'
        if (-not (Test-Path -LiteralPath $steamapps -PathType Container)) { continue }
        $commonDir = Join-Path $steamapps 'common'
        # 1) appmanifest_*.acf: match by the manifest "name" field (verified afterwards by layout.toc)
        $acfs = @(Get-ChildItem -LiteralPath $steamapps -Filter 'appmanifest_*.acf' -File -ErrorAction SilentlyContinue)
        foreach ($acf in $acfs) {
            try {
                $raw = [System.IO.File]::ReadAllText($acf.FullName)
                $nameMatch = [regex]::Match($raw, '"name"\s+"([^"]+)"')
                $dirMatch  = [regex]::Match($raw, '"installdir"\s+"([^"]+)"')
                if ($nameMatch.Success -and $dirMatch.Success -and ($nameMatch.Groups[1].Value -match 'EA SPORTS FC|FC\s*27')) {
                    $candidate = Join-Path $commonDir $dirMatch.Groups[1].Value
                    $resolved = Resolve-DataRootCandidate $candidate
                    if ($resolved) { return $resolved }
                }
            } catch { }
        }
        # 2) folder-name scan inside steamapps\common (still verified by layout.toc afterwards)
        if (Test-Path -LiteralPath $commonDir -PathType Container) {
            $dirs = @(Get-ChildItem -LiteralPath $commonDir -Directory -ErrorAction SilentlyContinue |
                      Where-Object { $_.Name -match 'EA SPORTS FC|FC\s*27' })
            foreach ($d in $dirs) {
                $resolved = Resolve-DataRootCandidate $d.FullName
                if ($resolved) { return $resolved }
            }
        }
    }
    return $null
}

function Find-DataRootInGamesFolders {
    try { $drives = [System.IO.DriveInfo]::GetDrives() } catch { return $null }
    foreach ($drive in @($drives)) {
        if ($drive.DriveType -ne [System.IO.DriveType]::Fixed) { continue }
        foreach ($baseName in @('Games', 'EA Games')) {
            $base = Join-Path $drive.RootDirectory.FullName $baseName
            if (-not (Test-Path -LiteralPath $base -PathType Container)) { continue }
            $subs = @(Get-ChildItem -LiteralPath $base -Directory -ErrorAction SilentlyContinue)
            foreach ($sub in $subs) {
                $resolved = Resolve-DataRootCandidate $sub.FullName
                if ($resolved) { return $resolved }
                $subs2 = @(Get-ChildItem -LiteralPath $sub.FullName -Directory -ErrorAction SilentlyContinue)
                foreach ($sub2 in $subs2) {
                    $resolved2 = Resolve-DataRootCandidate $sub2.FullName
                    if ($resolved2) { return $resolved2 }
                }
            }
        }
    }
    return $null
}

function Find-DataRoot {
    if ($DataRoot) {
        $resolved = Resolve-DataRootCandidate $DataRoot
        if ($resolved) { return $resolved }
        throw "The given -DataRoot '$DataRoot' is not an FC 27 Data folder (it must contain layout.toc and a Win32 subfolder, or be the game folder containing Data)."
    }
    if ($env:FC27_DATA_ROOT) {
        $resolved = Resolve-DataRootCandidate $env:FC27_DATA_ROOT
        if ($resolved) { return $resolved }
        throw "Environment variable FC27_DATA_ROOT='$env:FC27_DATA_ROOT' is not an FC 27 Data folder."
    }
    # Ancestors of the script folder and of the current folder
    $starts = @()
    if ($PSScriptRoot) { $starts += $PSScriptRoot }
    try { $starts += (Get-Location).Path } catch { }
    foreach ($start in @($starts)) {
        $current = $start
        for ($i = 0; $i -lt 8 -and $current; $i++) {
            $resolved = Resolve-DataRootCandidate $current
            if ($resolved) { return $resolved }
            $parent = [System.IO.Path]::GetDirectoryName($current)
            if (-not $parent -or $parent -eq $current) { break }
            $current = $parent
        }
    }
    $steamResolved = Find-DataRootInSteamLibraries
    if ($steamResolved) { return $steamResolved }
    $gamesResolved = Find-DataRootInGamesFolders
    if ($gamesResolved) { return $gamesResolved }

    # Fallback: ask once (the user can drag the Data folder into this window)
    while ($true) {
        $answer = Read-Host 'Paste ONLY the Data folder path and press Enter, e.g. C:\Games\EA Sports FC 27\Data (a whole RUN_EXTRACT.bat command also works), or Enter to abort'
        if ([string]::IsNullOrWhiteSpace($answer)) { throw 'Aborted: no FC 27 Data folder was provided.' }
        $resolved = Resolve-DataRootCandidate $answer.Trim()
        if ($resolved) { return $resolved }
        Write-Warning 'That is not an FC 27 Data folder. Try again.'
    }
}

# --------------------------------------------------------------------------------------------
# Frostbite native DB parser (same format as layout.toc) - validation + chunk->directory map
# --------------------------------------------------------------------------------------------
function Read-DbByte {
    if ($script:DbPos -ge $script:DbData.Length) { throw "layout.toc DB: unexpected end of file at $($script:DbPos)." }
    $b = [int]$script:DbData[$script:DbPos]
    $script:DbPos = $script:DbPos + 1
    return $b
}

function Read-DbVarint {
    [long]$value = 0
    [int]$shift = 0
    while ($true) {
        $b = Read-DbByte
        if ($shift -gt 56) { throw 'layout.toc DB: varint is too long.' }
        $value = $value -bor ([long]($b -band 127) -shl $shift)
        if (($b -band 128) -eq 0) { return $value }
        $shift += 7
    }
}

function Read-DbCString {
    $start = $script:DbPos
    $end = $start
    while ($end -lt $script:DbData.Length -and $script:DbData[$end] -ne 0) { $end = $end + 1 }
    if ($end -ge $script:DbData.Length) { throw "layout.toc DB: unterminated string at $start." }
    $text = [System.Text.Encoding]::GetEncoding(28591).GetString($script:DbData, $start, $end - $start)
    $script:DbPos = $end + 1
    return $text
}

function Get-DbFixedSize {
    param([int]$Type)
    switch ($Type) {
        6 { return 1 }
        8 { return 4 }
        11 { return 4 }
        9 { return 8 }
        12 { return 8 }
        15 { return 16 }
        16 { return 20 }
        default { return $null }
    }
}

function Read-DbNode {
    param([int]$Depth)
    $tag = Read-DbByte
    $type = $tag -band 31
    $node = [PSCustomObject]@{ Type = $type; Named = $false; Name = ''; Payload = $null; Children = @() }
    if ($type -eq 0) { return $node }
    $node.Named = (($tag -band 128) -eq 0)
    if ($node.Named) { $node.Name = Read-DbCString }
    if ($type -eq 1 -or $type -eq 2) {
        if ($Depth -ge 64) { throw 'layout.toc DB: containers nest too deep.' }
        $size = Read-DbVarint
        $endPos = $script:DbPos + $size
        if ($endPos -gt $script:DbData.Length) { throw "layout.toc DB: container '$($node.Name)' runs past end of file." }
        $children = @()
        while ($script:DbPos -lt $endPos) {
            $child = Read-DbNode ($Depth + 1)
            if ($child.Type -eq 0) { break }
            $children += $child
        }
        if ($script:DbPos -ne $endPos) { throw "layout.toc DB: container '$($node.Name)' length mismatch (pos=$($script:DbPos), end=$endPos)." }
        $node.Children = $children
    } elseif ($type -eq 7 -or $type -eq 19) {
        $size = [int](Read-DbVarint)
        if (($script:DbPos + $size) -gt $script:DbData.Length) { throw "layout.toc DB: blob '$($node.Name)' is truncated." }
        $payload = New-Object -TypeName 'byte[]' -ArgumentList $size
        if ($size -gt 0) { [System.Array]::Copy($script:DbData, $script:DbPos, $payload, 0, $size) }
        $script:DbPos += $size
        $node.Payload = $payload
    } else {
        $size = Get-DbFixedSize $type
        if ($null -eq $size) { throw "layout.toc DB: unsupported value type $type at $($script:DbPos)." }
        if (($script:DbPos + $size) -gt $script:DbData.Length) { throw "layout.toc DB: fixed value '$($node.Name)' is truncated." }
        $payload = New-Object -TypeName 'byte[]' -ArgumentList $size
        [System.Array]::Copy($script:DbData, $script:DbPos, $payload, 0, $size)
        $script:DbPos += $size
        $node.Payload = $payload
    }
    return $node
}

function Get-NodeField {
    param($Node, [string]$Key)
    if ($null -eq $Node) { return $null }
    foreach ($child in @($Node.Children)) {
        if ($child.Named -and $child.Name -eq $Key) { return $child }
    }
    return $null
}

function Get-NodeText {
    param($Node)
    if ($null -eq $Node -or $null -eq $Node.Payload) { return $null }
    $len = $Node.Payload.Length
    if ($len -gt 0 -and $Node.Payload[$len - 1] -eq 0) { $len = $len - 1 }
    if ($len -le 0) { return '' }
    return [System.Text.Encoding]::GetEncoding(28591).GetString($Node.Payload, 0, $len)
}

function Parse-LayoutToc {
    param([string]$LayoutPath)
    $bytes = [System.IO.File]::ReadAllBytes($LayoutPath)
    if ($bytes.Length -le 0x22C) { throw "layout.toc is too small ($($bytes.Length) bytes)." }
    if (-not ($bytes[0] -eq 0 -and $bytes[1] -eq 0xD1 -and $bytes[2] -eq 0xCE -and $bytes[3] -eq 0x01)) {
        throw 'layout.toc: invalid envelope magic (expected 00 D1 CE 01).'
    }
    $script:DbData = $bytes
    $script:DbPos = 0x22C
    $root = Read-DbNode 0
    if ($script:DbPos -ne $bytes.Length) {
        throw "layout.toc: root DB node ended at $($script:DbPos) but the file is $($bytes.Length) bytes (trailing data) - validation failed."
    }
    $manifest = Get-NodeField $root 'installManifest'
    if ($null -eq $manifest) { throw 'layout.toc: installManifest node not found.' }
    $chunksNode = Get-NodeField $manifest 'installChunks'
    if ($null -eq $chunksNode -or $chunksNode.Type -ne 1) { throw 'layout.toc: installManifest.installChunks (list) not found.' }
    $map = @{}
    foreach ($entry in @($chunksNode.Children)) {
        $pNode = Get-NodeField $entry 'persistentIndex'
        if ($null -eq $pNode) { continue }
        if ($pNode.Type -ne 8 -or $null -eq $pNode.Payload -or $pNode.Payload.Length -ne 4) {
            throw 'layout.toc: persistentIndex is not a 4-byte integer node.'
        }
        $index = [long][System.BitConverter]::ToUInt32($pNode.Payload, 0)
        $name = Get-NodeText (Get-NodeField $entry 'name')
        $installBundle = Get-NodeText (Get-NodeField $entry 'installBundle')
        $directory = ''
        if ($name) { $directory = $name }
        elseif ($installBundle) {
            if ($installBundle.StartsWith('Win32/')) { $directory = $installBundle.Substring(6) } else { $directory = $installBundle }
        }
        if ([string]::IsNullOrWhiteSpace($directory)) { throw "layout.toc: chunk $index has an empty archive directory." }
        $key = [string]$index
        if ($map.ContainsKey($key)) { throw "layout.toc: duplicate persistentIndex $index." }
        $map[$key] = $directory
    }
    $superBundlesNode = Get-NodeField $root 'superBundles'
    $superCount = 0
    if ($null -ne $superBundlesNode) { $superCount = @($superBundlesNode.Children).Count }
    return [PSCustomObject]@{
        ChunkDirByIndex = $map
        SuperBundleCount = $superCount
        InstallChunkCount = @($chunksNode.Children).Count
        FileSize = $bytes.Length
    }
}

# --------------------------------------------------------------------------------------------
# CAS archive resolution (directory from layout.toc; file number = archive number)
# --------------------------------------------------------------------------------------------
function Get-CasArchiveFile {
    param([string]$ResolvedDataRoot, [string]$RelativeDir, [long]$ArchiveNumber)
    $relPath = ($RelativeDir -split '/') -join [System.IO.Path]::DirectorySeparatorChar
    $folder = Join-Path (Join-Path $ResolvedDataRoot 'Win32') $relPath
    if (-not (Test-Path -LiteralPath $folder -PathType Container)) {
        throw "Archive folder not found: $folder"
    }
    $byNumber = @{}
    $found = @(Get-ChildItem -LiteralPath $folder -Filter '*.cas' -File -ErrorAction Stop)
    foreach ($file in $found) {
        if ($file.BaseName -match '(\d+)$') {
            $num = [long]$Matches[1]
            if ($byNumber.ContainsKey([string]$num)) { throw "Duplicate archive number $num in folder: $folder" }
            $byNumber[[string]$num] = $file.FullName
        }
    }
    $key = [string]$ArchiveNumber
    if (-not $byNumber.ContainsKey($key)) {
        $available = (@($byNumber.Keys) | Sort-Object) -join ', '
        throw "Archive number $ArchiveNumber not found in folder '$folder'. Available archive numbers: $available"
    }
    return $byNumber[$key]
}

# --------------------------------------------------------------------------------------------
# Reporting
# --------------------------------------------------------------------------------------------
function New-ResultRow {
    param($Slice, [int]$Index, [string]$Status, [long]$ActualSize, [string]$Hash, [string]$ErrorText, [string]$OutputFile, [string]$ArchivePath, [string]$DirRel)
    $archiveFileName = ''
    if ($ArchivePath) { $archiveFileName = [System.IO.Path]::GetFileName($ArchivePath) }
    return [PSCustomObject]@{
        Index       = $Index
        TocFile     = [string]$Slice.Toc
        Bundle      = [string]$Slice.Bundle
        ChunkHex    = [string]$Slice.ChunkHex
        ChunkDec    = [long]$Slice.ChunkDec
        ChunkDir    = $DirRel
        Archive     = [long]$Slice.Archive
        ArchiveFile = $archiveFileName
        ArchivePath = $ArchivePath
        Offset      = [long]$Slice.Offset
        StoredSize  = [long]$Slice.Size
        ActualSize  = $ActualSize
        OutputFile  = $OutputFile
        SHA256      = $Hash
        Status      = $Status
        Error       = $ErrorText
    }
}

function Write-Reports {
    param(
        [object[]]$Results,
        $LayoutInfo,
        [string]$ResolvedDataRoot,
        [string]$ResolvedOutputRoot,
        [string]$Mode,
        [string]$ZipPath,
        [string]$FailureText
    )
    $csvPath = Join-Path $ResolvedOutputRoot 'extraction_report.csv'
    $txtPath = Join-Path $ResolvedOutputRoot 'extraction_report.txt'
    $rows = @($Results)
    if ($rows.Count -gt 0) {
        $rows | Export-Csv -LiteralPath $csvPath -NoTypeInformation -Encoding UTF8
    } else {
        '' | Set-Content -LiteralPath $csvPath -Encoding UTF8
    }
    $expectedTotal = [long]0
    foreach ($r in $rows) { $expectedTotal += [long]$r.StoredSize }
    $okCount = @($rows | Where-Object { $_.Status -eq 'SUCCESS' }).Count
    $lines = New-Object System.Collections.ArrayList
    [void]$lines.Add('EA SPORTS FC 27 - 141 assets extraction report')
    [void]$lines.Add('')
    [void]$lines.Add("Mode / result : $Mode")
    [void]$lines.Add("Data folder   : $ResolvedDataRoot")
    [void]$lines.Add("Output folder : $ResolvedOutputRoot")
    if ($LayoutInfo) {
        [void]$lines.Add("layout.toc    : $($LayoutInfo.FileSize) bytes; validation OK (root DB node ends exactly at EOF); installChunks=$($LayoutInfo.InstallChunkCount); superBundles=$($LayoutInfo.SuperBundleCount)")
    }
    [void]$lines.Add("Slices        : $($rows.Count) total; SUCCESS=$okCount")
    [void]$lines.Add("Expected bytes: $expectedTotal (sum of stored sizes)")
    if ($ZipPath) { [void]$lines.Add("ZIP           : $ZipPath") } else { [void]$lines.Add('ZIP           : NOT created') }
    if ($FailureText) {
        [void]$lines.Add('')
        [void]$lines.Add("Failure detail:")
        [void]$lines.Add($FailureText)
    }
    [void]$lines.Add('')
    [void]$lines.Add('Per-slice detail (see extraction_report.csv for the full table):')
    foreach ($r in $rows) {
        [void]$lines.Add(("{0:D3} [{1}] chunk={2} archive={3} offset={4} stored={5} actual={6} file={7}" -f [int]$r.Index, $r.Status, $r.ChunkHex, $r.Archive, $r.Offset, $r.StoredSize, $r.ActualSize, $r.OutputFile))
    }
    [System.IO.File]::WriteAllLines($txtPath, [string[]]$lines.ToArray(), [System.Text.Encoding]::UTF8)
    return @{ Csv = $csvPath; Txt = $txtPath }
}

function Get-SliceOutputFileName {
    param($Slice, [int]$Index)
    $leaf = ([string]$Slice.Bundle -split '/')[-1]
    $leaf = $leaf -replace '[^A-Za-z0-9._-]', '_'
    $tocShort = ([string]$Slice.Toc) -replace '\.toc$', ''
    $name = '{0:D3}__{1}__{2}.bin' -f $Index, $tocShort, $leaf
    if ($name.Length -gt 180) { $name = $name.Substring(0, 180) + '.bin' }
    return $name
}

# --------------------------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------------------------
$script:Results = @()
$LayoutInfo = $null
$ResolvedDataRoot = $null
$ResolvedOutputRoot = $null
$ReportPaths = $null

try {
    # Windows PowerShell 5.1: ConvertFrom-Json returns a top-level JSON array as ONE
    # object, so @(... | ConvertFrom-Json) would count it as 1. Assign first, then wrap.
    $parsedSlices = $script:SliceDataJson | ConvertFrom-Json
    $slices = @($parsedSlices)
    if ($slices.Count -ne 141) { throw "Embedded slice table must contain exactly 141 entries, found $($slices.Count)." }

    Write-Host "FC27 slice extractor v$($script:ExtractorVersion) (141 assets)"
    $extraArgs = @($args)
    if ($extraArgs.Count -gt 0) {
        $DataRoot = ((@($DataRoot) + $extraArgs) -join ' ').Trim()
        Write-Host "Received DataRoot (joined): $DataRoot"
    }
    Write-Step 'Locating FC 27 Data folder...'
    $ResolvedDataRoot = Find-DataRoot
    Write-Ok "Data folder: $ResolvedDataRoot"

    if ($OutputRoot) {
        $ResolvedOutputRoot = [System.IO.Path]::GetFullPath($OutputRoot)
    } else {
        $baseDir = if ($PSScriptRoot) { $PSScriptRoot } else { (Get-Location).Path }
        $ResolvedOutputRoot = Join-Path $baseDir 'FC27_Stage3d_Output'
    }
    $dataFull = [System.IO.Path]::GetFullPath($ResolvedDataRoot).TrimEnd('\', '/')
    $outFull = [System.IO.Path]::GetFullPath($ResolvedOutputRoot).TrimEnd('\', '/')
    if ($outFull.StartsWith($dataFull + '\') -or $outFull.StartsWith($dataFull + '/')) {
        throw 'Output folder must be outside the game Data folder.'
    }
    New-Item -ItemType Directory -Path $ResolvedOutputRoot -Force | Out-Null
    $slicesDir = Join-Path $ResolvedOutputRoot 'slices'

    Write-Step 'Validating layout.toc and resolving chunk directories...'
    $LayoutInfo = Parse-LayoutToc (Join-Path $ResolvedDataRoot 'layout.toc')
    Write-Ok "layout.toc valid: $($LayoutInfo.FileSize) bytes, $($LayoutInfo.InstallChunkCount) install chunks, $($LayoutInfo.SuperBundleCount) superbundles."

    # Expected directory per chunk (from the supplied, verified layout.toc). A mismatch stops everything.
    $expectedDirByChunk = @{}
    foreach ($s in $slices) {
        $ck = [string][long]$s.ChunkDec
        if ($expectedDirByChunk.ContainsKey($ck) -and $expectedDirByChunk[$ck] -ne [string]$s.ExpectedDir) {
            throw "Internal slice table inconsistency for chunk $ck."
        }
        $expectedDirByChunk[$ck] = [string]$s.ExpectedDir
    }
    foreach ($ck in @($expectedDirByChunk.Keys)) {
        if (-not $LayoutInfo.ChunkDirByIndex.ContainsKey($ck)) {
            throw "layout.toc does not contain chunk $ck required by the slice table. Extraction stopped."
        }
        $actualDir = [string]$LayoutInfo.ChunkDirByIndex[$ck]
        if ($actualDir -ne $expectedDirByChunk[$ck]) {
            throw "Chunk $ck directory mismatch: layout.toc says '$actualDir', slice table expects '$($expectedDirByChunk[$ck])'. Extraction stopped."
        }
        Write-Ok "Chunk $ck -> Win32/$actualDir"
    }

    Write-Step 'Preflight: resolving archives and checking every offset...'
    $archiveInfoByKey = @{}
    $preflightErrors = New-Object System.Collections.ArrayList
    $seenKeys = @{}
    foreach ($s in $slices) {
        $key = '{0}|{1}' -f [long]$s.ChunkDec, [long]$s.Archive
        if ($seenKeys.ContainsKey($key)) { continue }
        $seenKeys[$key] = $true
        $dirRel = [string]$LayoutInfo.ChunkDirByIndex[[string][long]$s.ChunkDec]
        try {
            $archivePath = Get-CasArchiveFile $ResolvedDataRoot $dirRel ([long]$s.Archive)
            $archiveInfoByKey[$key] = @{ Path = $archivePath; Length = (Get-Item -LiteralPath $archivePath).Length; DirRel = $dirRel }
            Write-Ok "Archive chunk=$([string]$s.ChunkHex) #$([long]$s.Archive): $archivePath ($( (Get-Item -LiteralPath $archivePath).Length ) bytes)"
        } catch {
            [void]$preflightErrors.Add($_.Exception.Message)
        }
    }
    $sliceErrorByIndex = @{}
    for ($i = 0; $i -lt $slices.Count; $i++) {
        $s = $slices[$i]
        $key = '{0}|{1}' -f [long]$s.ChunkDec, [long]$s.Archive
        if (-not $archiveInfoByKey.ContainsKey($key)) { continue }
        $end = [long]$s.Offset + [long]$s.Size
        $archiveLen = [long]$archiveInfoByKey[$key].Length
        if ([long]$s.Offset -lt 0 -or [long]$s.Size -le 0 -or $end -gt $archiveLen) {
            $msg = "Slice #$($i + 1) ($($s.Bundle)): offset $($s.Offset) + size $($s.Size) = $end exceeds archive length $archiveLen."
            $sliceErrorByIndex[[string]($i + 1)] = $msg
            [void]$preflightErrors.Add($msg)
        }
    }
    if ($preflightErrors.Count -gt 0) {
        for ($i = 0; $i -lt $slices.Count; $i++) {
            $s = $slices[$i]
            $key = '{0}|{1}' -f [long]$s.ChunkDec, [long]$s.Archive
            $archPath = ''; $dirRel = ''
            if ($archiveInfoByKey.ContainsKey($key)) { $archPath = $archiveInfoByKey[$key].Path; $dirRel = $archiveInfoByKey[$key].DirRel }
            if ($sliceErrorByIndex.ContainsKey([string]($i + 1))) {
                $script:Results += New-ResultRow $s ($i + 1) 'PREFLIGHT_FAILED' 0 '' $sliceErrorByIndex[[string]($i + 1)] '' $archPath $dirRel
            } else {
                $script:Results += New-ResultRow $s ($i + 1) 'NOT_RUN' 0 '' 'Preflight failed; extraction was not started.' '' $archPath $dirRel
            }
        }
        $null = Write-Reports $script:Results $LayoutInfo $ResolvedDataRoot $ResolvedOutputRoot 'FAILED (preflight)' $null ($( $preflightErrors -join "`n" ))
        throw "Preflight failed with $($preflightErrors.Count) error(s). No slices were extracted and no ZIP was created. See extraction_report.csv/.txt in: $ResolvedOutputRoot"
    }
    Write-Ok 'Preflight passed: all 141 assets fit inside their archives.'

    if ($PreflightOnly) {
        for ($i = 0; $i -lt $slices.Count; $i++) {
            $s = $slices[$i]
            $key = '{0}|{1}' -f [long]$s.ChunkDec, [long]$s.Archive
            $script:Results += New-ResultRow $s ($i + 1) 'PREFLIGHT_OK' 0 '' '' '' $archiveInfoByKey[$key].Path $archiveInfoByKey[$key].DirRel
        }
        $null = Write-Reports $script:Results $LayoutInfo $ResolvedDataRoot $ResolvedOutputRoot 'PREFLIGHT OK (nothing extracted)' $null $null
        Write-Ok 'Preflight-only mode finished. No slices were extracted.'
        exit 0
    }

    Write-Step 'Extracting 141 assets (read-only access to CAS files)...'
    New-Item -ItemType Directory -Path $slicesDir -Force | Out-Null
    $streams = @{}
    $failureText = $null
    try {
        for ($i = 0; $i -lt $slices.Count; $i++) {
            $s = $slices[$i]
            $index = $i + 1
            $key = '{0}|{1}' -f [long]$s.ChunkDec, [long]$s.Archive
            $archivePath = $archiveInfoByKey[$key].Path
            $dirRel = $archiveInfoByKey[$key].DirRel
            $outputName = Get-SliceOutputFileName $s $index
            $targetPath = Join-Path $slicesDir $outputName
            $outStream = $null
            try {
                if (-not $streams.ContainsKey($key)) {
                    $streams[$key] = [System.IO.File]::OpenRead($archivePath)
                }
                $inStream = $streams[$key]
                [void]$inStream.Seek([long]$s.Offset, [System.IO.SeekOrigin]::Begin)
                $outStream = [System.IO.File]::Create($targetPath)
                $buffer = New-Object -TypeName 'byte[]' -ArgumentList 1048576
                [long]$remaining = [long]$s.Size
                [long]$written = 0
                while ($remaining -gt 0) {
                    $toRead = [int][System.Math]::Min([long]$buffer.Length, $remaining)
                    $read = $inStream.Read($buffer, 0, $toRead)
                    if ($read -le 0) { throw "Unexpected end of archive while reading slice #$index at byte $($written) of $($s.Size)." }
                    $outStream.Write($buffer, 0, $read)
                    $written += $read
                    $remaining -= $read
                }
                $outStream.Dispose(); $outStream = $null
                $actualSize = (Get-Item -LiteralPath $targetPath).Length
                if ($actualSize -ne [long]$s.Size) {
                    throw "Size mismatch for slice #$index`: expected $($s.Size) bytes, actual $actualSize bytes."
                }
                $hash = (Get-FileHash -LiteralPath $targetPath -Algorithm SHA256).Hash
                $script:Results += New-ResultRow $s $index 'SUCCESS' $actualSize $hash '' $outputName $archivePath $dirRel
                Write-Host ("  [{0:D3}/141] OK  {1}" -f $index, $outputName)
            } catch {
                if ($null -ne $outStream) { try { $outStream.Dispose() } catch { } }
                if (Test-Path -LiteralPath $targetPath) { Remove-Item -LiteralPath $targetPath -Force -ErrorAction SilentlyContinue }
                $script:Results += New-ResultRow $s $index 'FAILED' 0 '' $_.Exception.Message $outputName $archivePath $dirRel
                $failureText = "Extraction stopped at slice #$index ($($s.Bundle)): $($_.Exception.Message) The partial file was deleted. No ZIP was created."
                break
            }
        }
    } finally {
        foreach ($k in @($streams.Keys)) {
            try { $streams[$k].Dispose() } catch { }
        }
    }

    if ($failureText) {
        $null = Write-Reports $script:Results $LayoutInfo $ResolvedDataRoot $ResolvedOutputRoot 'FAILED' $null $failureText
        throw $failureText
    }

    $zipPath = Join-Path $ResolvedOutputRoot 'FC27_Stage3d_LocDBs_en.zip'
    $ReportPaths = Write-Reports $script:Results $LayoutInfo $ResolvedDataRoot $ResolvedOutputRoot 'SUCCESS' $zipPath $null

    Write-Step 'Creating ZIP...'
    if (Test-Path -LiteralPath $zipPath) { Remove-Item -LiteralPath $zipPath -Force }
    try {
        Compress-Archive -LiteralPath @($slicesDir, $ReportPaths.Csv, $ReportPaths.Txt) -DestinationPath $zipPath -CompressionLevel Optimal -ErrorAction Stop
    } catch {
        if (Test-Path -LiteralPath $zipPath) { Remove-Item -LiteralPath $zipPath -Force -ErrorAction SilentlyContinue }
        $null = Write-Reports $script:Results $LayoutInfo $ResolvedDataRoot $ResolvedOutputRoot 'FAILED (zip)' $null $_.Exception.Message
        throw "ZIP creation failed; the incomplete ZIP was deleted. $($_.Exception.Message)"
    }
    try {
        Add-Type -AssemblyName System.IO.Compression.FileSystem -ErrorAction Stop
        $zip = [System.IO.Compression.ZipFile]::OpenRead($zipPath)
        try { $entryCount = $zip.Entries.Count } finally { $zip.Dispose() }
        if ($entryCount -lt 143) { throw "ZIP entry count is $entryCount, expected at least 143 (141 assets + 2 reports)." }
    } catch {
        Write-Warning "ZIP content verification was not completed: $($_.Exception.Message)"
    }

    Write-Host ''
    Write-Ok 'DONE: 141/141 slices extracted and verified.'
    Write-Host "Output folder : $ResolvedOutputRoot"
    Write-Host "Report (CSV)  : $($ReportPaths.Csv)"
    Write-Host "Report (TXT)  : $($ReportPaths.Txt)"
    Write-Host "ZIP           : $zipPath"
    Write-Host 'Upload only this ZIP (plus nothing else) to Dropbox. Do not upload the CAS archives.'
    exit 0
} catch {
    Write-FailLine $_.Exception.Message
    try {
        $errorLogDir = $ResolvedOutputRoot
        if (-not $errorLogDir -and $PSScriptRoot) { $errorLogDir = $PSScriptRoot }
        if (-not $errorLogDir) { $errorLogDir = (Get-Location).Path }
        $errorLogPath = Join-Path $errorLogDir 'FC27_extractor_error.txt'
        $errorText = "FC27 extractor v$($script:ExtractorVersion)`r`nDataRoot(param)=$DataRoot`r`nResolvedDataRoot=$ResolvedDataRoot`r`nOutputRoot=$ResolvedOutputRoot`r`nError:`r`n$($_.Exception.ToString())"
        [System.IO.File]::WriteAllText($errorLogPath, $errorText, [System.Text.Encoding]::UTF8)
        Write-Host "Error log: $errorLogPath (send this file if you need help)"
    } catch { }
    if ($ResolvedOutputRoot -and (Test-Path -LiteralPath $ResolvedOutputRoot)) {
        try {
            if ($script:Results.Count -eq 0 -and -not (Test-Path -LiteralPath (Join-Path $ResolvedOutputRoot 'extraction_report.csv'))) {
                $null = Write-Reports @() $LayoutInfo $ResolvedDataRoot $ResolvedOutputRoot 'FAILED' $null $_.Exception.Message
            }
        } catch { }
        Write-Host "Details: $ResolvedOutputRoot\extraction_report.csv and extraction_report.txt"
    }
    exit 1
}
