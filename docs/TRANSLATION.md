# Translation and text-package guide

## Catalog principles

- Game IDs and English source text must come from a verified extraction of the user's installation.
- Never invent menu, career, police, racer, subtitle, or achievement text to fill the template.
- Keep stable IDs and preserve placeholders such as `{player}`, `%s`, and `%(name)s`.
- Store logical Persian in `fa_translation.json`; generate visual/presentation-form output separately.
- Review context, length, punctuation, mixed Latin terms, and consistency across all requested categories.

## Categories

The schema covers `main_menu`, `settings`, `career`, `race_description`, `loading_screen`, `notification`, `instructions`, `achievement`, `statistics`, `results`, `police_comms`, `racer_comms`, `subtitles`, and `misc`.

## Import and validate

For a recovered HPR bare `wording_<id>` mapping, use the structural adapter
instead of manually renaming JSON keys. It preserves the Persian text and
rejects missing or empty English source rows:

```bash
python tools/import_hpr_dialogue_draft.py \
  --language-file /path/to/extracted/0001.dat \
  --draft /path/to/fa_logical.json \
  --source-output /path/to/en_source.json \
  --translation-output /path/to/fa_translation.json \
  --source-resource LANGUAGE/0001.BNDL
```

The adapter output is still research data and must remain in an ignored local
area. A complete 771-row dialogue draft is not a complete 9,303-entry HPR
language catalog; check `coverage.json` and the package manifest before any
further work.

For a verified CSV extraction, use:

```bash
python tools/import_text_entries.py --input verified_text.csv --output data/strings/en_source.json
```

Edit `data/strings/fa_translation.json`, then run:

```bash
python tools/build_text_package.py \
  --source data/strings/en_source.json \
  --translation data/strings/fa_translation.json \
  --output build/game-text-package
```

The builder returns an error for missing, extra, empty, or placeholder-mismatched entries unless `--allow-incomplete` is explicitly supplied. An empty extraction template is never reported as complete.

## Shaping note

The optional visual file is for a renderer verified not to shape text itself. Do not install it blindly into a renderer that already performs Arabic shaping. Test Persian punctuation, ZWNJ, mixed Persian/English text, digits, and long UI strings in the actual game.
