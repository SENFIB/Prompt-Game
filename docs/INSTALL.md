# Installation and usage guide

## Important status

This repository is an offline localization/modding foundation, **not a completed in-game Persian mod**. It does not contain game text, game audio, or a verified Chameleon binary patch. Read `docs/FEASIBILITY_REPORT.md` before applying anything to a game installation.

## 1. Python setup

Python 3.10 or newer is required. On Windows, use Command Prompt or PowerShell:

```bat
py -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
```

On Linux/macOS:

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
```

For development tests, also install `requirements-dev.txt`.

## 2. Standalone language configuration

Graphical interface:

```bash
python tools/configure.py
```

To keep settings beside a specific game installation:

```bash
python tools/configure.py --game-root "C:\Games\Need For Speed Hot Pursuit Remastered"
```

Or use the headless CLI:

```bash
python tools/settings_cli.py --settings .\.venv-settings.json --text-lang fa
python tools/settings_cli.py --settings .\.venv-settings.json --audio-lang fa_dub
python tools/settings_cli.py --settings .\.venv-settings.json
```

The JSON contains independent `text_lang` and `audio_lang` fields. Changing one does not change the other. The standalone UI is not an in-game language hook.

## 3. Detect and inventory the actual installation

Use the folder containing `NFS11Remastered.exe`:

```bash
python tools/detect_game.py --game-root "C:\Games\NFS-HPR" --output .\game-detection.json
python tools/discover_resources.py --game-root "C:\Games\NFS-HPR" --output .\game-resources.json
```

These commands are read-only with respect to game files. Detection records a fingerprint and readable PE file/product version strings when present; otherwise the version remains `unknown`. It does not claim a universal version or decode a resource format. The resource report is metadata only and may be large.

## 4. Build the standalone UI text/font package

```bash
python tools/build_text_package.py \
  --source data/strings/mod_ui_en.json \
  --translation data/strings/mod_ui_fa.json \
  --output build/mod-ui-package
```

The package contains logical Persian, optional visual output, coverage, a manifest, and the OFL-licensed font. It does not contain or modify game assets.

Verify the font independently:

```bash
python tools/verify_font.py
```

## 5. Safe installer dry run and mod-only staging example

The example manifest stages font files under `NFSMods_Persian` in the selected game folder. It does **not** make the game use those fonts and does not install text or audio.

```bash
python tools/install.py \
  --game-root "C:\Games\NFS-HPR" \
  --manifest data/install_manifest.mod_only.example.json
```

The default is a dry run. To apply it:

```bash
python tools/install.py \
  --game-root "C:\Games\NFS-HPR" \
  --manifest data/install_manifest.mod_only.example.json \
  --apply
```

To restore the files:

```bash
python tools/uninstall.py --game-root "C:\Games\NFS-HPR"
# Review the dry run, then:
python tools/uninstall.py --game-root "C:\Games\NFS-HPR" --apply
```

Backups are retained under `NFSMods_Persian/backup`. Uninstall refuses to overwrite a target that changed after installation or a backup whose hash does not match the receipt. After uninstall, reinstalling with the same manifest can reuse a retained backup only when both the backup and the current original target match the expected hash; otherwise it refuses rather than overwriting either file.

### Text-only test handoff

For the current text-only dialogue test, use
`dropbox/hpr-persian-text-only-test.zip`. It contains no SPS, WAV, MP3, or
Persian dub files and manages only `LANGUAGE/0001.BNDL`. Its README contains
the dry-run, install, and restore commands. It is a 771-row test candidate,
not a complete language catalog or an HPR-tested final mod.

## 6. Four-state game text and dialogue-audio switching

For a package with verified text and dialogue SPS variants, use
`tools/language_modes.py` instead of manually copying files.  It supports
`en_en`, `fa_en`, `en_fa_dub`, and `fa_fa_dub`, restores the original axis when
switching, and keeps music/engine/SFX files out of the managed set unless they
are explicitly and separately authorized.  See `docs/LANGUAGE_MODES.md`.

```bat
py -3 tools/language_modes.py --game-root "C:\Games\NFS-HPR" --manifest .\language_modes.json --mode fa_fa_dub
py -3 tools/language_modes.py --game-root "C:\Games\NFS-HPR" --manifest .\language_modes.json --mode fa_fa_dub --apply
py -3 tools/uninstall.py --game-root "C:\Games\NFS-HPR" --apply
```

The default is a dry run.  The mode receipt and original-file backups make
switching and uninstall reversible; they do not prove HPR compatibility.

A private synthetic test handoff is available at
`dropbox/hpr-persian-four-mode-synthetic-test.zip`.  Its README contains the
mode commands and QC warnings.  It is not a final localization or final dub;
the executable fingerprint and actual HPR runtime must still be verified on
your Windows installation.

## 7. Game text workflow — required before a real package

1. Run the read-only detection/resource inventory on the exact Windows installation.
2. Use a verified format-specific extraction method for that build. For the targeted dialogue-reference subset, `tools/extract_hpr_speech.py` reads an already unpacked HPR GAMELOGIC tree; see `docs/HPR_RESOURCE_RESEARCH.md`. Do **not** use Frostbite `Data/Win32/Loc` instructions merely because they work for another NFS title.
3. Export a CSV with `id`, `category`, `source`, and optionally `context` columns. Keep proprietary extracted assets local and do not redistribute them.
4. Import the CSV:

   ```bash
   python tools/import_text_entries.py --input verified_text.csv --output data/strings/en_source.json
   ```

5. Fill `data/strings/fa_translation.json` with translations keyed by the same IDs. Preserve placeholders and review every requested category.
6. Build and inspect the package:

   ```bash
   python tools/build_text_package.py \
     --source data/strings/en_source.json \
     --translation data/strings/fa_translation.json \
     --output build/game-text-package
   ```

7. Test shaping and font integration in the actual game before creating a fingerprinted replacement manifest.

The empty templates in the repository are intentional; they are not a completed translation.

## 8. Audio workflow

Read `data/audio/PRODUCTION_SPEC.md`. Populate `data/audio/dialogue_inventory.csv` from verified source metadata and licensed recordings, then validate:

```bash
python tools/dialogue_inventory.py --input data/audio/dialogue_inventory.csv
```

No audio generation or injection is performed by this repository. Original English audio, music, engine sounds, environmental effects, and unrelated SFX must remain independent and unchanged.

## 9. Full game installation

A full installer manifest must include the detected executable SHA-256 and only verified target files. The generic transaction can back up and restore those files, but it cannot determine whether a BNDL, audio asset, font, or localization resource is correct. Do not apply a manifest copied from another game or engine.

Test on a backed-up installation, then verify all four text/audio combinations and automatic uninstall in game. See `docs/COMPATIBILITY_TESTING.md` for the required matrix.
