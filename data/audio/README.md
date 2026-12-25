# Persian audio package — not produced

No dialogue WAV, EA-encoded asset, voice recording, Persian dub, or game audio
asset is included in this repository. Read-only research on the supplied HPR
resources has identified `ScriptLine`/`Speech` wording and localized audio ID
references, and seven source SPS samples have been decoded for format checks.
That is not a complete verified dialogue inventory or a playable audio package;
generating invented lines would violate the project requirements.

Use `dialogue_inventory.csv` as the header-only inventory template and read
`PRODUCTION_SPEC.md` before recording. `tools/extract_hpr_speech.py` can regenerate
read-only reference metadata from an unpacked HPR GAMELOGIC tree; its output may
contain proprietary text and must stay outside Git. `tools/dialogue_inventory.py`
validates metadata and reports missing translations/recordings; it does not
synthesize voice or modify audio.

The original English dialogue must remain available as an independent audio
selection. Music, engine sounds, environmental effects, and unrelated SFX must
not be touched.
