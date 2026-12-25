# String catalogs

- `en_source.json` and `fa_translation.json` are **empty game-text extraction
  templates**. They deliberately contain no invented NFS dialogue or menu
  strings. The game installation and a verified text extraction are required
  before a complete game translation package can be produced.
- `mod_ui_en.json` and `mod_ui_fa.json` contain the complete string set for the
  standalone configuration window in this repository. They are not represented
  as game text.
- Catalog IDs are stable. Keep placeholders such as `{player}` or `%s` identical
  in source and translation. The builder reports missing, extra, empty, and
  placeholder-mismatched entries.
- Logical Persian remains in `*_fa.json`. Optional visual output is generated
  separately by `tools/build_text_package.py`; do not overwrite logical text
  with presentation forms.
