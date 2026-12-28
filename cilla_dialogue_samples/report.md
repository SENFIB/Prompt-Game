# Cilla v2 Dialogue Test — Technical Report

Generated: 2026-12-28T14:10:03Z · Model: **cilla-lite (Cilla Lite v2)** (`cilla-lite`) ·
Auth env var: `CILLA_API_KEY` (value never logged) · Auth result: **ok**

## Summary
- Real API authentication: **ok** (plan: {'id': 'free', 'name': 'Free', 'commercial': False})
- Lines requested: 5 existing project dialogue lines (one per project emotion context)
- Lines generated & verified: 5/5
- Credits consumed (sum of per-request `X-Cilla-Credits`): 0.0
- Usage before: {'limit': 10000, 'used': 1648, 'remaining': 8352} · after: {'limit': 10000, 'used': 2508, 'remaining': 7492}

## Files
| # | wave | character (gender) | Cilla voice | emotion: project -> API | status | dur s | credits | file |
|---|------|--------------------|-------------|--------------------------|--------|-------|---------|------|
| 1 | 921908 | female_formal (F) | parisa | calm_conversation -> neutral (no tag) | ok | 3.6 | 0.0 | `01_calm_neutral_921908_parisa.wav` |
| 2 | 921547 | male_drama (M) | shahin | confidence_authority -> neutral (no tag) | ok | 4.04 | 0.0 | `02_confidence_authority_921547_shahin.wav` |
| 3 | 818900 | female_expressive (F) | mana | urgency_tension -> angry | ok | 8.54 | 0.0 | `03_urgency_dispatch_818900_mana.wav` |
| 4 | 922260 | female_expressive (M) | milad | happiness_excitement -> happy | ok | 11.6 | 0.0 | `04_happiness_excitement_922260_milad.wav` |
| 5 | 786636 | male_epic (M) | shahin | surprise_shock -> happy on final sentence only | ok | 29.71 | 0.0 | `05_surprise_shock_786636_shahin.wav` |

Comparison file: `comparison_cilla_dialogue_5.wav` (the five samples in order, 0.7 s silence between).

## Emotion support (requested -> Cilla API reality)
The official API natively supports only `[happy]`, `[angry]`, `[sad]` inline tags
(optional `:intensity`) and `[pause Xs]`. There is **no native fear, anxiety,
surprise or urgency tag**; those are approximated, documented per line:

| Project/requested emotion | Cilla delivery used | Native? |
|---|---|---|
| calm_conversation | neutral, temperature 0.30 | n/a (no tag) |
| confidence_authority | neutral, temperature 0.25 (steadier) | n/a (no tag) |
| urgency_tension / urgency | `[angry]` 0.8–0.9 + `[pause 0.3s]` between clauses, temp 0.50 | approximation |
| happiness_excitement / happiness | `[happy:0.85]`, temp 0.45 | native |
| surprise_shock / surprise | narration neutral; final question `[happy:0.7]` | approximation |
| anger | `[angry:0.9]` | native (director mapping, unused by these 5 picks) |
| sadness | `[sad:0.85]` | native (director mapping, unused by these 5 picks) |
| fear | `[sad:0.6]` + pauses + temp 0.70 | approximation (director mapping) |
| anxiety | `[sad:0.5]` + temp 0.65 | approximation (director mapping) |
| neutral | no tag | native |

Character->voice map (gender-preserved, from existing script assignments):
female_formal->parisa, female_expressive->mana, male_calm->milad,
male_epic->shahin, male_drama->shahin; gender fallback F->mahtab, M->milad.

## API basis (verified against official docs, app.oncillaai.com/docs)
- Base URL `https://api.oncillaai.com`; auth header `x-api-key` (or Bearer) from `CILLA_API_KEY`.
- `POST /v1/tts` -> WAV 24 kHz mono 16-bit; documented fields only (unknown fields = HTTP 400).
- Models: `cilla-lite` (Cilla Lite v2, best quality, 1 credit/character) and `cilla-mini` (0.7/char).
- Voices: parisa, mana, mahtab, neda (female); milad, shahin (male). All on both models.
- Costs reported via `X-Cilla-Credits` / `X-Request-ID` response headers; balance via `GET /v1/usage` (free).
- Errors: 400 bad input, 401 key, 402 credits exhausted, 413 too large, 429 concurrency (Retry-After), 500/503.

## Audio verification performed
Each output was checked with the stdlib WAV parser: RIFF container, 1 channel,
16-bit samples, 24000 Hz, non-zero frames, non-silent RMS. Results are in
`manifest.json` (duration, bytes, sha256 prefix per file). **No listening/quality
judgment is claimed by this script** — naturalness must be evaluated by ear.

## Limitations
- Free plan: 10,000 credits/month, **1 concurrent request** (this test is sequential),
  and **non-commercial use only** — a commercial game release needs a paid plan (Starter+) or written permission.
- No native fear/anxiety/surprise/urgency tags (approximations above); no speech-rate control in the API.
- Max 5,000 characters per request (all 5 lines are far below).
- Vendor states generated audio carries an inaudible watermark.
- This run used the sandbox/CI network path; if generation fails, see `STATUS.md` in this folder.

## How to (re)run
- Local: set `CILLA_API_KEY` in your shell, then
  `python scripts/voice_api/generate_cilla_dialogue_test.py`
- CI: repository secret `CILLA_API_KEY` (Settings -> Secrets and variables -> Actions),
  then push a change to this script/workflow or dispatch the workflow. The key must never be committed.
