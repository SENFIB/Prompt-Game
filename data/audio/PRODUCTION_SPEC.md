# Persian dialogue production specification

## Status and inputs

This is a production specification, not a claim that an audio package exists.
Before recording, obtain a complete verified extraction from the user's exact
Windows installation and fill `dialogue_inventory.csv`. The local HPR research
extractor can help identify wording/audio references, but its partial results
are not a production inventory. Each row must identify a stable line ID,
speaker, source text, source asset path and SHA-256, duration, and the
appropriate dialogue category. Do not infer asset formats or offsets from a
different NFS title.

## Voices and licensing

- Use natural, high-quality Persian voice actors with documented permission for
  this fan mod and its distribution terms. Record the actor/release/license in
  every inventory row; do not use an unlicensed voice clone or synthetic voice.
- Give police and racer speakers distinct, appropriate characteristics while
  preserving the source performance's emotional intent. Avoid exaggerated or
  inconsistent accents.
- Keep a consistent pronunciation guide for vehicle names, ranks, places, and
  technical terms. Record pickups and alternate takes without changing line IDs.

## Recording and timing

- Record at a documented, lossless production format (for example 48 kHz/24-bit
  WAV), with consistent microphone level and noise reduction. The final codec,
  sample rate, channel layout, and container must be derived from the actual
  source asset and the verified game tool; do not assume them here.
- Match the source line's start/end timing and preserve intentional pauses.
  Do not stretch or cut the underlying music, engine, or environmental beds.
- If a line cannot be matched accurately, mark it `needs_recording` or
  `rejected`; never ship a silent, truncated, or placeholder dialogue file as a
  completed line.

## Integration and preservation

- Only explicitly inventoried dialogue resources may be replaced. Keep the
  original English dialogue as a separate, untouched alternative.
- Music, engine sounds, tires, weather, impacts, UI sounds, and all unrelated
  SFX must remain byte-identical unless separately authorized and documented.
- Verify each target asset's format with the appropriate tool for the detected
  game build. A tool used for another engine or game is not sufficient proof.
- Test all four independent combinations: Persian/English text × Persian
  dub/English audio. Changing text must not select audio and vice versa.

## Quality control and delivery

For every line, verify intelligibility, pronunciation, timing, speaker
consistency, loudness, noise, and synchronization with subtitles. Record a
before/after asset hash and a listening-test result. The package is ready only
when every required line has a licensed recording, a verified target asset,
and a completed QC report. Until then its manifest status remains
`not_produced` or `in_production`.
