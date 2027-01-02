# Two-Stage Persian Emotional Dubbing — Stage1 (Chatterbox neutral) + Stage2 (Vevo-Style EVC)

## What was built
- **Stage 1:** neutral Persian WAVs generated with the proven Chatterbox Persian Expressive engine (cast refs: MAIN male `02_tahami_long_ezafe`, FEM female `01_mana_cinema`; neutral params ex=0.35, cfg=0.5, temp=0.6).
- **Stage 2:** each Stage-1 WAV converted by **Vevo-Style** (Amphion/Vevo): content = Stage-1 audio, timbre reference = the Stage-1 audio itself (identity preserved by construction), style reference = a Persian ShEMO emotion clip (names recorded in manifest; ShEMO audio itself is NOT redistributed).
- Validation: faster-whisper (fa) ASR token-F1 vs intended text, ECAPA speaker cosine vs Stage-1 source, prosody metrics (duration ratio, F0, energy dynamics).

## Honest limitations (measured, not claimed)
- **Persian intelligibility is degraded by Vevo:** ASR token-F1 of converted audio is only 0.0–0.21 (Stage-1 neutral text is mostly recognizable phonetically, but Vevo's content tokens were trained on Emilia en/zh/de/fr/ja/ko — Persian phonetics are out-of-distribution). The converted speech sounds Persian-like but words are often garbled. **Human listening is required** — if words are wrong, this EVC path cannot be used for understandable Persian dubbing without a Persian-trained EVC model.
- Speaker identity IS preserved: ECAPA cosine vs the exact Stage-1 source = 0.75–0.87, and F0 stays in the source's male/female band.
- Emotion effect on prosody is modest (duration ratios 0.97–1.11, F0 medians shift slightly); whether the *felt* emotion reads correctly can only be judged by ear.

## License note
Vevo weights are CC-BY-NC-4.0 (non-commercial) — fine for this internal test, but a commercial game release would need a different/commercially-licensed EVC model or permission.

## Files
stage1/ = neutral sources · stage2/ = emotional conversions (MAIN: anger/extreme_anger/urgent/happiness/excitement/fear/anxiety_panic/sadness/surprise/confidence; FEM: anger/happiness) · comparison_all_emotions.wav = neutral→all emotions back-to-back · manifest.json = full settings/drives of truth · STAGE2_METRICS.md = metric table.

Stage-1 detail: {"texts": {"MAIN": "توپ به سمت دروازه میرود و بازیکن با پای راست شوت میزند", "FEM": "تیم میزبان در نیمه دوم بازی را بهتر شروع کرده است"}, "metrics": {"MAIN": {"duration_s": 4.8, "rms_db": -15.6, "logrms_std": 1.9716, "f0_median_hz": 77.5, "f0_iqr_pct": 30.7}, "FEM": {"duration_s": 3.98, "rms_db": -13.8, "logrms_std": 1.2462, "f0_median_hz": 213.7, "f0_iqr_pct": 19.8}}}