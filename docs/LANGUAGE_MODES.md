# Four-state text and dialogue-audio switching

## Scope

The mode switcher implements the four independent combinations requested for
the fan mod:

| Mode | Text | Dialogue audio |
|---|---|---|
| `en_en` | English (original) | English (original) |
| `fa_en` | Persian | English (original) |
| `en_fa_dub` | English (original) | Persian dub |
| `fa_fa_dub` | Persian | Persian dub |

Changing one axis restores or installs only that axis's declared files.  The
other axis remains unchanged.  **Music, engine sounds, tires, weather,
impacts, police sirens, UI sounds, and every other non-dialogue audio file are
not scanned or replaced.**  A Persian audio variant must therefore be an
individual, verified dialogue SPS file at the same target path as the original
English dialogue SPS.  The English audio modes restore the original bytes from
the backup rather than requiring a second copy of every English asset.

This is a file-transaction tool, not an audio encoder or a game runtime hook.
It does not make an untested SPS or BNDL compatible with HPR.  Package status
and in-game compatibility must be recorded separately.

## Manifest

A language-mode manifest has `kind: "hpr-language-modes"`, the detected game
SHA-256, and exactly four mode entries.  Each file entry is explicit:

```json
{
  "source": "variants/fa_dub/EN_US/962149.SPS",
  "target": "EN_US/962149.SPS",
  "sha256": "<sha256 of the Persian SPS>",
  "target_sha256": "<sha256 of the original English SPS>"
}
```

`source` is relative to the manifest.  `target` is relative to the game root.
Every managed target must have a consistent `target_sha256` when it exists.
The English text and English audio modes can have empty `files` lists: when a
file is managed by another mode but is absent from the selected mode, the
switcher restores its original backup (or removes a newly created file).

The manifest must contain all four modes; an incomplete mode set is rejected
instead of silently presenting a partial implementation as complete.

## Windows commands

Extract the package outside the game folder, replace the game path with the
actual HPR installation, and run from the extracted folder:

```bat
py -3 tools/language_modes.py --game-root "C:\Games\NFS-HPR" --manifest .\language_modes.json --mode fa_en
py -3 tools/language_modes.py --game-root "C:\Games\NFS-HPR" --manifest .\language_modes.json --mode fa_en --apply
```

The first command is a dry run.  Use `--apply` only after reviewing it.  Switch
between modes with the same command and a different `--mode`; no reinstall is
needed.  The receipt is stored at `NFSMods_Persian/install_manifest.json` and
records the current mode and every managed file hash.

To remove the mod and restore the original game files:

```bat
py -3 tools/uninstall.py --game-root "C:\Games\NFS-HPR"
py -3 tools/uninstall.py --game-root "C:\Games\NFS-HPR" --apply
```

Backups are retained under `NFSMods_Persian/backup`.  A later installation can
reuse a retained backup only after its hash and the current original target
both match the manifest.  A changed target, changed backup, changed executable,
or changed manifest is refused rather than overwritten.

## Current production status

The four-state transaction and its fake-root tests are implemented.  A private
synthetic test ZIP has also passed an extracted-ZIP install/switch/uninstall/
reinstall sequence for all four states, including hash verification of every
managed target and unchanged engine/music sentinels.  This is a file-transaction
test only; it is not an HPR runtime test.

The recovered text draft still contains only 771 of the 9,303 language entries;
8,451 non-empty English entries remain untranslated.  The synthetic audio draft
contains 1,065 generated dialogue SPS variants.  Two referenced source SPS files
(`921474` and `921475`) decode as digital silence and were preserved unchanged
instead of being replaced with speech.  All 1,065 generated payloads decoded
successfully and matched the source SPS sample rate, channels, stream type,
loop flag, and sample count.  Thirteen lines required more than 2× time
compression and need priority listening review.

No Persian SPS in this draft should be described as a final dub until native
listening/timing review, license review, and an actual HPR test have passed.
Music, engine sounds, police sirens, UI sounds, and unrelated SFX are not in the
managed file set.
