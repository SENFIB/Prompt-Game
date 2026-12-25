# HPR resource research — verified local subset

**Date:** 2026-12-25
**Scope:** Read-only inspection of proprietary HPR resources supplied through the
connected Dropbox account. These files remain under `dropbox/` and other local
research directories; they are not committed to this repository.

## What was verified

The supplied extraction contains 13 HPR language bundles (`0001`–`0013`), with
9,303 language entries in each. There is no `fa` language bundle in that input.
The unpacked GAMELOGIC tree contains 1,883 `GenesysInstance` DATs. The targeted
research parser finds 574 `ScriptLine` roots and 1,090 `Speech` objects.

The important format finding is that dialogue wording and dialogue audio are
**separate references**:

- `Actual_Wording` is a Genesys resource-ID field whose value matches an ID in
  the HPR language DAT.
- Each `Speech` object has separate localized audio-resource ID lists named
  `de`, `en_US`, `es`, `fr`, `it`, `ja`, and `ru` in the inspected schema.
- A wording ID does not imply an SPS filename, and the earlier observed `+1`
  relationships are not a general mapping rule.
- Multiple audio IDs can belong to one wording ID. Empty lists and explicit
  zero IDs are preserved rather than silently discarded.

### Inventory counts

| Measurement | Result |
|---|---:|
| Speech objects | 1,090 |
| Non-empty wording IDs | 1,085 |
| Empty wording IDs | 5 |
| Non-empty English audio references | 1,077 |
| Empty English audio references | 13 |
| Distinct non-empty wording IDs | 776 |
| Distinct non-empty English audio IDs | 1,070 |
| Non-empty wording IDs missing from each of the 13 language tables | 0 |
| Wording IDs with multiple English recordings, among eligible records | 149 |
| Maximum English recordings observed for one wording ID | 4 |

The counts describe the supplied extraction, not a complete inventory of every
HPR asset or a certified subtitle/audio listening match. In particular, three
of the five empty-wording records still contain non-zero audio references; they
must not be treated as translatable dialogue lines without further context.

## Regenerate the research inventory

The repository tool is read-only and requires an already unpacked GAMELOGIC
tree. It does not unpack BNDLs, modify game files, or create audio:

```bash
python3 tools/extract_hpr_speech.py \
  --gamelogic-root /path/to/unpacked/GAMELOGIC \
  --language-file /path/to/unpacked/Language/FA_3B_D5_D8.dat \
  --output /tmp/hpr-speech-inventory.json
```

The JSON contains source-file paths, object offsets, ScriptLine IDs, wording
IDs, all localized audio lists, and optionally source text. **The output can
contain copyrighted game text and resource IDs. Keep it outside Git and do not
redistribute it as a mod asset.**

The language reader was checked against all 13 supplied language bundles: each
produced exactly 9,303 entries and matched the earlier extraction. The targeted
parser also cross-checked all 1,090 records against an independent research
parse with zero record mismatches. Duplicate `ScriptLine`, `Speech`, and
`Character` definitions across `GAMEPLAY` and `ROADDATA` had identical schemas;
ambiguous target schemas are rejected by this tool.

## Complete local reference inventory

`tools/inventory_hpr_assets.py` turns the speech JSON into a read-only asset
inventory. It includes every localized audio list, preserves zero IDs and
provenance, hashes local SPS files, and reads their bounded SPS v1 headers. It
does not include dialogue text, decode audio, or modify a game installation:

```bash
python tools/inventory_hpr_assets.py \
  --inventory /tmp/hpr-speech-inventory.json \
  --sps-root /path/to/local/SPS/files \
  --output /tmp/hpr-asset-inventory.json \
  --csv-output /tmp/hpr-asset-inventory.csv
```

For the supplied local subset, the result contains **7,383 distinct non-zero
audio IDs across all seven language fields**. Unique IDs per language are:

| Language | Distinct non-zero audio IDs |
|---|---:|
| de | 1,028 |
| en_US | 1,070 |
| es | 1,027 |
| fr | 1,026 |
| it | 1,055 |
| ja | 1,055 |
| ru | 1,122 |

These per-language counts overlap and must not be added together. There are
7,446 audio-list entries in total, including 13 explicit zero references. The
local scan found 132 numeric SPS files: 51 referenced IDs have a local file,
7,332 referenced IDs are not in this local subset, and 81 local files are not
referenced by the extracted Speech records. “Not in this local subset” does
not mean that a file is absent from the game or Dropbox.

The JSON and CSV are research artifacts containing proprietary resource IDs;
keep them outside Git. The inventory does not establish speaker identity,
character mapping, or a semantic listening match. Unreferenced local files are
listed for preservation and must not be treated as authorized dialogue targets.

## SPS decode samples

Seven files referenced by the extracted speech records were retrieved and
decoded with the locally built vgmstream CLI. All seven decoded as EALayer3,
48 kHz, mono audio. These hashes identify the exact local source files used for
this check.

| SPS ID | Bytes | Decoded duration | SHA-256 |
|---|---:|---:|---|
| 921583 | 55,504 | 5.800 s | `e8fa949a609077914739d3c8e0bb84f183a71873e10e4141d640736665be4c70` |
| 921584 | 42,428 | 4.083 s | `b40c2ec0244f00aaa28c21461bf7e6811ed2eea79748ac74262dc0505d03aa0a` |
| 819120 | 55,224 | 5.221 s | `28a8811219292619d3bfaeba76e16ba37ec2465aae2ac3a8937efac9bb51b873` |
| 818840 | 19,744 | 1.727 s | `4fe91745a296e14ae7abc511749512ecd700c22d7b6b3bdd25b54b3c2ff16d7b` |
| 962197 | 30,040 | 2.571 s | `3779ac70e4c3c07baaca0c79ce85b0b94767661a5f6f5e29d177a2e3aa4245c8` |
| 962198 | 18,656 | 1.615 s | `b41ce196cd5de7bd11d9bcdf31d9d8cdbd6a49dd1cdddeef6a2e08f3973dff74` |
| 921550 | 23,052 | 2.243 s | `e3089561a071988ac82d0386c65eec4c115de736fa190f083fce3fb76e0ecac3` |

Decoding proves that these samples are readable audio; it does **not** prove
that every referenced file exists, that a recording semantically matches its
wording ID, or that a replacement can be encoded and repacked safely. No SPS
encoder, HPR repacker, or in-game audio injection has been validated.

As a broader local check, all **132 numeric SPS files** in the supplied subset
were decoded with the local vgmstream CLI. All 132 decoded successfully, and
for every file the SPS header's sample rate, channel count, and sample count
matched the decoded WAV. The header/decoder comparison found **97 files at
48 kHz mono** and **35 files at 44.1 kHz mono**, all reported as EALayer3 v1.
This validates local metadata and decoding only; it is not an in-game test and
does not authorize replacement of unreferenced music, engine, environmental,
or other SFX files.

## Remaining work

1. Verify remote/file existence for the referenced IDs not present in the local
   subset, then complete speaker/character metadata and listening matches.
   The local JSON/CSV inventory is a starting point, not a production manifest.
2. Complete and review the Persian text catalog; the repository's game-text
   catalog is still intentionally not a finished translation.
3. Obtain licensed Persian recordings and preserve original English audio as an
   independent alternative.
4. Validate an HPR-compatible SPS encoder and repacking process on a backed-up
   Windows installation.
5. Test installation, byte-exact uninstall, and all four text/audio combinations
   in the actual game. No Windows HPR or in-game environment is available here.

See `docs/FEASIBILITY_REPORT.md` and `data/audio/PRODUCTION_SPEC.md` for the
broader project status and safety requirements.
