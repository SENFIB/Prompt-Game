# NFS HPR — Persian localization & dual-language foundation

این مخزن چارچوب و ابزارهای بومی‌سازی فارسی برای **Need for Speed Hot Pursuit Remastered (2020, PC)** را در خود دارد. این نسخه **مد کامل و تست‌شده داخل بازی نیست**: برای تکمیل متن و دوبله به فایل‌های بازی، استخراج معتبر و تولید صدای دارای مجوز نیاز است.

> **Status:** offline foundation and read-only HPR resource research implemented and tested. No original game assets, fabricated dialogue, or unverified binary patches are included. This is not a complete in-game Persian mod.

## What is included

| Component | Status |
|---|---|
| Independent persisted TEXT and AUDIO settings | Implemented; all four combinations tested |
| Standalone bilingual Tkinter configuration UI | Implemented; headless controller tested |
| Persian/Arabic shaping and RTL utilities | Implemented; offline tests passed |
| Vazirmatn font files + SIL OFL 1.1 license | Included; 6/6 font checks passed |
| Standalone UI Persian catalog | Complete, 13/13 entries |
| Game-text extraction/translation templates | Empty delivery templates; recovered 771-row dialogue draft validated locally, not a complete game catalog |
| HPR dialogue/asset research | Read-only `ScriptLine`/`Speech` extractor and local SPS reference inventory; 13 language DATs, 1,067 source SPS decodes, and 1,065 synthetic SPS payload/header checks passed; 771-row draft adapted |
| Dialogue inventory + audio production specification | Synthetic draft batch generated for testing; listening, native review, and HPR QC pending |
| Read-only game detection/resource inventory | Implemented |
| Reversible manifest installer/uninstaller | Implemented; fake-root tests passed |
| Four-state text/dialogue-audio mode switcher | Implemented; only explicitly listed dialogue SPS files are managed; fake-root tests passed |
| Feasibility, installation, translation, and testing reports | In `docs/` |

## Quick start

```bash
python3 -m venv .venv
. .venv/bin/activate                 # Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt
```

Run the standalone configuration window:

```bash
python tools/configure.py
```

Or change the two settings independently from the CLI:

```bash
python tools/settings_cli.py --settings ./settings.json --text-lang fa
python tools/settings_cli.py --settings ./settings.json --audio-lang fa_dub
python tools/settings_cli.py --settings ./settings.json
```

The settings file has separate fields:

```json
{
  "schema_version": 1,
  "text_lang": "fa",
  "audio_lang": "en"
}
```

Text choices are `fa` and `en`; audio choices are `fa_dub` and `en`. Changing one axis never changes the other.

## Detect an actual game installation

Use the folder containing `NFS11Remastered.exe` on the user's Windows PC:

```bash
python tools/detect_game.py --game-root "C:\Games\NFS-HPR"
python tools/discover_resources.py --game-root "C:\Games\NFS-HPR" --output ./game-resources.json
```

These tools only inspect metadata. Public references identify the remaster as Chameleon-engine; **do not apply Frostbite `Data/Win32/Loc` or Frosty instructions without verifying the actual build**.

## HPR dialogue reference research

For an already unpacked HPR GAMELOGIC tree, the read-only research extractor can inventory `ScriptLine`/`Speech` wording and localized audio references:

```bash
python tools/extract_hpr_speech.py \
  --gamelogic-root /path/to/unpacked/GAMELOGIC \
  --language-file /path/to/unpacked/Language/FA_3B_D5_D8.dat \
  --output /tmp/hpr-speech-inventory.json
```

This does not unpack BNDLs, modify game files, encode audio, or prove in-game compatibility. The output can contain proprietary game text and IDs; keep it outside Git. To inventory all localized audio IDs and optional local SPS metadata, run `tools/inventory_hpr_assets.py` with that JSON and a local SPS directory. Its JSON/CSV outputs also contain proprietary IDs and must stay outside Git. See `docs/HPR_RESOURCE_RESEARCH.md` for verified counts, limitations, and decode results.

## Recovered dialogue draft — research only

The recovered bare `wording_<id>` mapping can be adapted to the builder's
catalog schema without changing any Persian text:

```bash
python tools/import_hpr_dialogue_draft.py \
  --language-file /path/to/extracted/0001.dat \
  --draft /path/to/fa_logical.json \
  --source-output /path/to/en_source.json \
  --translation-output /path/to/fa_translation.json \
  --source-resource LANGUAGE/0001.BNDL

python tools/build_text_package.py \
  --source /path/to/en_source.json \
  --translation /path/to/fa_translation.json \
  --output /path/to/dialogue-package
```

The current local research artifact is `dropbox/hpr-persian-dialogue-draft-validated.zip`.
It contains 771 validated dialogue rows, text/visual catalogs, the licensed
font, and ten synthetic WAV drafts. It is **not** a complete HPR game-text
translation or an installable mod: the 9,303-entry language DAT still has
8,451 non-empty untranslated entries, and native review, final audio, HPR
repacking, and in-game testing remain required. Keep extracted source text and
IDs in the ignored research area; do not copy the package into the game.

## Build and test

```bash
PYTHONPATH=src python -m unittest discover -s tests -t . -v
python tools/verify_font.py
python tools/build_text_package.py --output build/mod-ui-package
```

Current offline result: **54 tests passed**, font verification **6/6**, standalone UI catalog **13/13**. The HPR research extractor also matched all 13 supplied language tables (9,303 entries each); all 1,067 local source SPS files passed header/decoder checks. The synthetic draft's 1,065 generated SPS files also passed payload decode and source-header comparisons. These are structural checks, not listening or HPR playback approval.

## Text-only dialogue test handoff

For a test with the original audio left untouched, use
`dropbox/hpr-persian-text-only-test.zip`. This package contains no SPS, WAV,
MP3, or Persian dub files; it manages only `LANGUAGE/0001.BNDL` and includes a
reversible installer. Its extracted ZIP passed fake-root install, restore,
reinstall, and restore checks with an audio sentinel unchanged. It contains
771 recovered dialogue rows, not a complete language catalog, and has not been
tested in HPR.

## Four-state text and dialogue-audio switching

`tools/language_modes.py` can switch between English/Persian text and
English/Persian dialogue audio independently (`en_en`, `fa_en`, `en_fa_dub`,
and `fa_fa_dub`).  It manages only files explicitly listed in the manifest;
music, engine sounds, sirens, and other non-dialogue audio are never included
implicitly.  See `docs/LANGUAGE_MODES.md` for the manifest format and Windows
commands.  The current recovered text/audio drafts are not a completed final
dub or an HPR-tested mod.

A private synthetic test handoff is available at
`dropbox/hpr-persian-four-mode-synthetic-test.zip`. It contains 771 recovered
Persian dialogue text rows and 1,065 synthetic dialogue SPS variants; two
referenced source SPS files are digital-silence placeholders and are preserved
unchanged. The extracted ZIP passed fake-root install/switch/uninstall/
reinstall checks for all four states, with engine and music sentinels unchanged.
It is **not** a final dub: listening/native review and actual Windows HPR
playback remain pending, and 8,451 non-empty language-catalog entries are still
untranslated. Thirteen lines required more than 2× time compression and are
priority QC items.

## Safe file installation

The installer defaults to a dry run. The included example stages only mod-owned font files; it is not a game text/audio installation:

```bash
python tools/install.py --game-root "C:\Games\NFS-HPR" \
  --manifest data/install_manifest.mod_only.example.json

# Apply only after reviewing the dry run:
python tools/install.py --game-root "C:\Games\NFS-HPR" \
  --manifest data/install_manifest.mod_only.example.json --apply

python tools/uninstall.py --game-root "C:\Games\NFS-HPR" --apply
```

A real game manifest requires a matching executable fingerprint and verified target formats. The transaction backs up originals, rejects unsafe paths and unverified replacements, and refuses to overwrite changed files during uninstall.

## Documentation

- `docs/FEASIBILITY_REPORT.md` — research, engine correction, architecture, blockers, and deliverable status.
- `docs/HPR_RESOURCE_RESEARCH.md` — verified local HPR language/dialogue references and SPS decode samples.
- `docs/INSTALL.md` — setup, configuration, detection, packaging, install/uninstall instructions.
- `docs/LANGUAGE_MODES.md` — four-state text/dialogue-audio switching and preservation rules.
- `docs/TRANSLATION.md` — verified extraction and catalog workflow.
- `docs/COMPATIBILITY_TESTING.md` — actual test results and the required Windows test matrix.
- `data/audio/PRODUCTION_SPEC.md` — licensed voice, timing, QC, and audio-preservation requirements.

## Legal and safety

The source is MIT-licensed; Vazirmatn is separately licensed under SIL OFL 1.1. No original copyrighted game assets are redistributed. Persian voice recordings must have documented permission. Music, engine sounds, environmental effects, unrelated SFX, and original English dialogue must be preserved as independent alternatives.
