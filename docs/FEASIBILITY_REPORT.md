# Technical feasibility report

**Project:** NFS Hot Pursuit Remastered (2020, Windows PC) Persian localization and independent dual-language audio
**Report date:** 2026-12-25
**Status:** offline foundation and read-only HPR resource research implemented; **not an in-game-tested or complete game mod**

## 1. Executive conclusion

The repository now contains a tested settings model, a standalone bilingual configuration UI, Persian shaping utilities, a licensed Vazirmatn font package, catalog validation/packaging tools, dialogue-inventory tooling, read-only game discovery, a reversible manifest-driven file transaction, and a read-only HPR `ScriptLine`/`Speech` research extractor.

Proprietary HPR resources supplied through Dropbox have now provided a verified local subset of language and dialogue references. This does not make the project a complete mod: no Windows HPR installation or in-game environment is available, and the translation, complete asset inventory, licensed Persian recordings, SPS encoding/repacking, and runtime integration remain unfinished. The game-text and game-audio delivery templates are therefore still intentionally incomplete and marked as such. No fabricated dialogue or binary game modification is included.

The most important research correction is that public references identify this remaster as a **Chameleon-engine** title. Frostbite `Data/Win32/Loc` and Frosty/NFSToolHB instructions must not be applied to this game without independent evidence for the exact installed build. [1][2][3]

## 2. Repository inspection and discovery performed

- The initial repository was a greenfield checkout containing only `README.md`.
- The current branch is `arena/7ec03895-game-mod`, based on the supplied initial commit.
- No direct Windows filesystem or runnable Windows HPR installation is available. Dropbox supplied proprietary resource copies for read-only research; they remain outside Git.
- Public modding references were inspected for engine, executable, bundle, ASI-loader, localization, and audio considerations.
- The local Vazirmatn files and their SIL OFL 1.1 license were inspected and glyph coverage was checked with fontTools.
- `tools/discover_resources.py` provides a read-only metadata inventory for a user-supplied game root. It does not decode proprietary resources or extract copyrighted assets.
- `tools/extract_hpr_speech.py` provides a separate, explicitly scoped read-only parser for an already unpacked HPR GAMELOGIC tree and an HPR language DAT. `tools/inventory_hpr_assets.py` adds local audio-ID/reference and SPS metadata inventory without decoding or modifying assets. See `docs/HPR_RESOURCE_RESEARCH.md` for verified subset and limitations.

## 3. Engine and format findings

| Question | Finding | Consequence |
|---|---|---|
| Engine | PCGamingWiki lists **Chameleon** for Hot Pursuit Remastered. [1][2] | Do not assume Frostbite localization chunks. |
| Executable | Community HPR projects refer to `NFS11Remastered.exe`; this is a signature hint, not a version guarantee. [5] | Detection records the executable hash, size, and PE timestamp. |
| Resource containers | Public HPR projects mention BNDL/BUNDLE files and ASI plugins. [5][6][7] | These are leads for reverse engineering, not permission to guess offsets or formats. |
| Frostbite locale tool | NFSToolHB documents Frostbite string/histogram chunks. [3] | Research-only for this project unless the actual HPR files prove compatibility. |
| Frosty/audio tools | Frosty forks and EA audio encoders are documented for other Frostbite/NFS workflows. [4] | Not wired into the HPR installer and not represented as compatible. |
| Local verification | Proprietary HPR resource copies were unpacked for research; no runnable Windows installation is available. | The targeted Genesys/language subset is locally evidenced, but the complete build and runtime layout remain unverified. |

The earlier working assumption about `Data/Win32/Loc/<lang>.sb` is deliberately **not** an active installer assumption. The active code uses build signatures and refuses unverified game-file replacements.

### Local HPR research findings

The supplied inputs contain 13 language bundles (`0001`–`0013`), each with 9,303 entries; no `fa` bundle was present. The targeted parser found 574 `ScriptLine` roots and 1,090 `Speech` objects in 1,883 extracted Genesys instance DATs. `Actual_Wording` is a resource-ID reference to the language table, while the localized audio fields are separate ID lists. Thus wording IDs must not be treated as SPS filenames or related by a universal `+1` rule.

There are 1,085 non-empty wording IDs and 1,077 non-empty English audio references; five wording IDs and 13 English audio references are empty/zero. All 1,085 non-empty wording IDs resolve in every supplied language table. There are 776 distinct non-empty wording IDs and 1,070 distinct non-empty English audio IDs; repeated wording can intentionally have multiple voice recordings. Across all seven localized audio fields, the local asset inventory found 7,383 distinct non-zero audio IDs and 7,446 audio-list entries including zero references. Of 132 numeric SPS files in the supplied local subset, 51 referenced IDs have a local file and 81 files are unreferenced by the extracted Speech records. All 132 local files decoded successfully with vgmstream and their header metadata matched the decoded WAVs. Exact counts, provenance rules, formats, and sample hashes are in `docs/HPR_RESOURCE_RESEARCH.md`.

These findings are research evidence only. They do not establish a complete text catalog, a verified SPS encoder/repacker, or compatibility with the user's exact Windows build.

## 4. Independent text and audio selection

`src/modcore/settings.py` stores two separate fields:

```json
{
  "schema_version": 1,
  "text_lang": "fa",
  "audio_lang": "en"
}
```

- Text values: `fa`, `en`.
- Audio values: `fa_dub`, `en`.
- `set_text_lang` changes only text; `set_audio_lang` changes only audio.
- Writes use a temporary file and `os.replace` for atomic persistence.
- All four combinations are generated and tested: Persian/English text × Persian dub/English audio.
- The standalone Tkinter UI and `tools/settings_cli.py` use the same store. The UI does not infer one axis from the other.

This is a working settings foundation. An actual in-game settings hook still requires a verified runtime integration for the detected HPR build; the standalone UI is not claimed to change the game's own language setting.

## 5. Persian text and typography

### Shaping pipeline

The recommended conversion is:

```
visual = python_bidi_get_display(arabic_reshaper_reshape(logical_persian))
```

This is appropriate only for a renderer that does not perform its own Arabic shaping/RTL layout. The actual HPR renderer must be tested before pre-shaped strings are installed. If the renderer shapes text itself, feeding it presentation forms would be incorrect.

`src/modcore/shaping.py` provides:

- Unicode-derived Arabic/Persian isolated, initial, medial, and final forms.
- Lam-alef ligatures and contextual joining.
- ZWNJ and combining-mark preservation, plus ZWJ handling.
- A standard-library bidi fallback for ordinary single-line UI text, including Persian and European numbers, Latin runs, punctuation, and common mirrored brackets.
- Optional full `arabic-reshaper` + `python-bidi` backends for complete Unicode behavior.

The fallback deliberately rejects explicit bidi embedding/override controls when the full backend is unavailable. Rare malformed ZWJ/combining-mark sequences can differ from third-party reshaper behavior; the full backend is recommended for production catalogs.

### Font

Bundled files are Vazirmatn Regular, Bold, Medium, SemiBold, Light, and the variable font. The included license is SIL Open Font License 1.1. `tools/verify_font.py` checks all six files for the Persian/UI repertoire, Persian digits, ZWNJ, punctuation, and required presentation forms. The current local result is **6/6 fonts passed**.

Bundling a TTF does not prove that the game will load it. Font-atlas replacement, fallback, metrics, and consistent typography remain an integration task requiring the actual game resources.

## 6. Text localization status

Requested areas are represented in the catalog schema: main menu, settings, career, race descriptions, loading screens, notifications, instructions, achievements, statistics, results, police/racer communications, subtitles, and misc text.

Current files:

- `data/strings/en_source.json`: empty, explicitly marked `awaiting_game_files` game extraction template. A local research extraction now exists, but it has not been converted into a reviewed, category-complete source catalog.
- `data/strings/fa_translation.json`: empty corresponding translation template.
- `data/strings/mod_ui_en.json` and `mod_ui_fa.json`: complete **standalone configuration UI only** catalog (13/13 entries).

`tools/import_text_entries.py` can import a verified extraction CSV containing `id`, `category`, and `source`. `tools/build_text_package.py` validates IDs, missing/extra/empty entries, and placeholders, then writes logical Persian and optional visual output separately. It never invents game strings and never modifies a game binary.

## 7. Audio status and production requirements

No Persian audio package is included. The local research inventory now covers all extracted Speech audio IDs and local SPS metadata, and all 132 supplied local SPS files passed decode/header checks. Remote existence for the other referenced IDs, speaker metadata, listening checks, and licensed Persian recordings remain incomplete. `data/audio/dialogue_inventory.csv` remains a header-only template, and `package_manifest.example.json` has status `not_produced`.

`data/audio/PRODUCTION_SPEC.md` requires:

- verified source line IDs, speaker metadata, source asset paths, hashes, and durations;
- natural Persian voice actors with documented licenses;
- consistent speaker characterization and emotional intent;
- accurate timing and subtitle synchronization;
- preservation of original English dialogue, music, engine sounds, environmental effects, and unrelated SFX;
- format-specific integration only after the actual asset format is verified;
- complete listening/QC results before status can become ready.

`tools/dialogue_inventory.py` validates and reports inventory metadata. It does not synthesize speech or create placeholder dialogue.

## 8. Installation, backup, and uninstall safety

The installer is manifest-driven and format-agnostic:

- requires an explicit game root containing `NFS11Remastered.exe`;
- records SHA-256, file size, PE timestamp, readable PE file/product version strings when present, and known data signatures;
- refuses path traversal, symlink path components, duplicate targets, and unverified game-file targets;
- requires a matching executable fingerprint and a known HPR data signature for targets outside the mod-owned folder;
- backs up originals and atomically replaces files;
- rolls back files and the receipt if installation fails;
- refuses uninstall if the executable, installed target, or backup has changed;
- restores original bytes and retains the backup archive for audit.

The example manifest stages only mod-owned font files. It is not an HPR text/audio installation manifest. A real game manifest must be produced only after the exact resource formats and targets have been verified.

## 9. Deliverable status

| Deliverable | Current status |
|---|---|
| Complete source for offline foundation | Implemented |
| Standalone configuration UI | Implemented; graphical display not tested in headless sandbox |
| Independent persisted settings | Implemented and tested |
| Persian shaping utilities | Implemented and offline-tested; renderer integration unverified |
| Vazirmatn font package | Included; glyph/license checks passed |
| Standalone UI Persian strings | Complete (13/13) |
| Complete game text package | Not produced: local source extraction exists, but category coverage, translation, review, and renderer testing remain |
| Persian audio package | Not produced: licensed recordings, complete inventory, and encoder/repack verification required |
| HPR dialogue/asset reference research | Read-only local subset and SPS inventory implemented and documented; not an installer or runtime integration |
| Automatic generic installer/uninstaller | Implemented and tested with fake roots; not tested on the game |
| Installation documentation | Provided |
| Compatibility/testing report | Provided; untested items explicitly listed |

## 10. Required inputs and next sequence

1. On the user's Windows PC, run `tools/detect_game.py` and `tools/discover_resources.py` against the actual installation and retain the JSON reports.
2. Use the read-only research extractor on the exact unpacked GAMELOGIC/language files and the asset-inventory tool on the referenced SPS files; verify complete remote asset existence, hashes, durations, speaker metadata, and listening matches. Do not redistribute proprietary assets with the mod.
3. Identify a documented format-specific Chameleon/HPR encoder and repacking tool, or develop one from verified reverse engineering. Do not substitute Frostbite instructions or assume the decoder is an encoder.
4. Translate the extracted entries, validate coverage/placeholders, and test the actual renderer/font pipeline on Windows.
5. Produce a complete dialogue inventory and licensed Persian recordings; verify source/target audio formats and preserve all non-dialogue audio.
6. Build a fingerprinted install manifest only for verified targets, test installation and byte-exact uninstall on a backed-up installation, then test all four language combinations in game.

## References

1. [PCGamingWiki — Need for Speed: Hot Pursuit Remastered](https://www.pcgamingwiki.com/wiki/Need_for_Speed:_Hot_Pursuit_Remastered)
2. [PCGamingWiki — Chameleon engine](https://www.pcgamingwiki.com/wiki/Engine:Chameleon)
3. [Punpude/NFSToolHB — Frostbite locale/histogram research](https://github.com/Punpude/NFSToolHB)
4. [HarGabt/FrostyToolsuite — research only](https://github.com/HarGabt/FrostyToolsuite)
5. [HungryManticore/NFSHPR-EventRandomizer — public HPR build/mod observations](https://github.com/HungryManticore/NFSHPR-EventRandomizer)
6. [AkaSokuro/NFSHPR-Decal-Library-Tool — public BNDL tooling observations](https://github.com/AkaSokuro/NFSHPR-Decal-Library-Tool)
7. [ThirteenAG/Ultimate-ASI-Loader](https://github.com/ThirteenAG/Ultimate-ASI-Loader)

These references are research leads, not proof of compatibility with the user's exact build. No original copyrighted game assets are redistributed by this repository.
