# Compatibility and testing report

## Tested environment

- Sandbox: Linux, Python 3.11, repository branch `arena/7ec03895-game-mod`.
- Optional shaping backends: `arabic-reshaper` and `python-bidi` installed in `.venv`.
- Font inspection: fontTools installed.
- No direct Windows PC, runnable NFS HPR installation, or in-game environment was available. Dropbox supplied proprietary resource copies for read-only research; no game files were modified.
- A local HPR subset was decoded: 13 language DATs and targeted Genesys dialogue references were inspected, and all 132 local numeric SPS files were decoded with vgmstream; seven referenced examples are documented in the research report.

## Automated results

Command:

```bash
. .venv/bin/activate
PYTHONPATH=src python -m unittest discover -s tests -t . -v
```

Current result with the declared development dependencies installed: **54 tests passed, no skips**. The added HPR research tests cover pointer lists, empty/multiple audio lists, language DAT decoding, source-text reporting, ambiguous-schema rejection, SPS header validation, reference/zero-ID inventory, hashes, duplicate local IDs, unchecked local inputs, and missing-file restore safety.

Coverage includes:

- Persian contextual forms and lam-alef ligatures.
- Fallback bidi ordering against `python-bidi` on the **same fallback-reshaped input**.
- Mixed Persian/Latin text, Persian and European digits, punctuation, brackets, ZWNJ, and common ZWJ cases.
- A deterministic 250-string mixed-text bidi sample.
- All four independent text/audio combinations and persistence across store instances.
- Catalog completeness, missing/extra entries, placeholders, and logical-vs-visual separation.
- Dialogue inventory validation and incomplete-package detection.
- Complete local Speech audio-ID inventory, zero references, SPS hashes, and duplicate/missing local-file handling.
- Executable signature/fingerprint detection.
- Installer happy paths, new-file removal, path traversal, wrong fingerprints, symlink rejection, changed-target protection, backup tamper detection, and receipt-failure rollback.
- Headless configuration controller independence.

Additional local checks:

```bash
python tools/verify_font.py
python tools/build_text_package.py --output /tmp/nfshpr-text-package
PYTHONPATH=src python -m compileall -q src tools tests
```

Results at the time of this report:

- Font verification: **6/6 passed**, no missing required Persian/UI code points.
- Standalone UI package: **13/13 entries translated**, `complete=true`.
- `compileall`: passed.
- An additional development comparison covered 3,000 randomized bidi inputs with no mismatches on the same fallback-reshaped input. This is not a substitute for Windows renderer testing.
- All 13 supplied HPR language DATs matched the earlier extraction exactly (9,303 entries each).
- The targeted HPR speech inventory contains 1,090 `Speech` objects; all 1,085 non-empty wording IDs resolve in every supplied language table.
- Seven referenced SPS examples were decoded and documented. The broader local scan decoded **132/132** numeric SPS files; all header sample rates, channel counts, and frame counts matched their decoded WAVs. The local formats were 97 files at 48 kHz mono and 35 at 44.1 kHz mono, all EALayer3 v1. This verifies local decoding/metadata only, not semantic listening matches, encoding, repacking, or in-game playback.
- The local asset inventory found **7,383 distinct non-zero audio IDs across seven languages**, with 51 referenced IDs having local files. The remaining referenced IDs are not present in that local subset and remain unverified for existence.

### Synthetic draft validation added later

The recovered target inventory contains 1,067 source SPS files. All 1,067 source
files decoded successfully; two (`921474` and `921475`) are digital-silence
placeholders. The synthetic draft contains 1,065 generated dialogue variants.
Every generated payload decoded successfully and matched its source SPS header
for codec, channels, sample rate, stream type, loop flag, and sample count. No
generated file decoded as digital silence, and no clipped samples were found in
the decoded signal audit. Thirteen lines required more than 2× time compression;
these remain priority listening-QC items.

The extracted test ZIP passed fake-root installation, all four independent mode
switches, uninstall, reinstall from retained backups, and a second uninstall.
Engine and music sentinel files remained unchanged. These checks do not establish
listening quality, native Persian review, license clearance, or HPR playback
compatibility.

### Text-only handoff validation

The separate `hpr-persian-text-only-test.zip` package contains no SPS, WAV, or
MP3 files and manages only `LANGUAGE/0001.BNDL`. Its extracted ZIP passed
fake-root dry-run, text installation, original restore, reinstall from the
verified retained backup, and a second restore. An audio sentinel remained
unchanged. This is still not an actual HPR runtime test, and the candidate
contains only the recovered 771 dialogue rows.

## Not tested / not claimed

| Area | Status |
|---|---|
| Actual HPR executable/version compatibility | Not tested; no runnable Windows installation |
| Chameleon text/resource format | Targeted Genesys/language subset decoded locally; complete format and installer compatibility remain unverified |
| In-game Persian shaping and RTL rendering | Not tested |
| Game font atlas replacement or typography | Not tested |
| Complete menus/career/race/results/comms/subtitles translation | Not produced; local source extraction exists, but category coverage, translation, and review remain |
| Persian voice recording or audio injection | Synthetic draft of 1,065 dialogue SPS variants produced; final licensed recording and listening approval not produced |
| SPS encoding and HPR repacking | Payload decode and source-header checks passed; HPR repacking/playback not validated |
| Music/engine/SFX preservation in the actual game | Not tested; production requirement documented |
| Graphical Tkinter window | Not launched in the headless sandbox; controller and persistence tested |
| Generic installer on a real game root | Not tested; fake-root transaction tests passed |
| Automatic uninstall on a real game root | Not tested; fake-root restoration tests passed |
| All four combinations in-game | Not tested; standalone state model and extracted-ZIP fake-root install/switch/uninstall/reinstall sequence passed |

## Required Windows test matrix

After verified game integration is available, test at least:

1. Text `fa` + audio `en`.
2. Text `fa` + audio `fa_dub`.
3. Text `en` + audio `fa_dub`.
4. Text `en` + audio `en`.
5. Change text while audio remains unchanged, and change audio while text remains unchanged; restart and verify persistence.
6. Main menu, settings, career, race descriptions, loading, notifications, instructions, achievements, statistics, results, police/racer comms, and subtitles.
7. Persian punctuation, ZWNJ words, mixed Persian/English names, Latin vehicle terms, and Persian/Latin digits.
8. Long strings at the game's actual font sizes; check clipping, fallback glyphs, and consistent typography.
9. Dialogue timing, speaker consistency, loudness, subtitles, and preservation of music/engine/environmental SFX.
10. Install, uninstall, and compare every original file hash; verify that changed user files are not overwritten.

## Known fallback limitation

The built-in bidi fallback handles ordinary single-line UI text but intentionally rejects explicit embedding/override controls. Install `requirements.txt` for the full Unicode backend. Rare malformed ZWJ/combining-mark sequences should be checked against the full backend before release.
