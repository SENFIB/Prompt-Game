# Chatterbox Persian — emotional reference A/B/C test (real audio)

Same text + same seed per emotion. A=baseline(no ref) B=ShEMO emotion-ref C=emotion-ref+best params. Metrics: logRMS-std and F0-IQR% measure expressiveness (prosody/energy variation); higher = more expressive delivery.

| emotion | method | dur(s) | RMS | peak | logRMS-std | F0 med | F0 IQR% | gen(s) |
|---|---|---|---|---|---|---|---|---|
| happiness | goal_A_baseline | 2.44 | 0.15318 | 1.0 | 1.738 | 157.2 | 56.5 | 32.0 |
| happiness | goal_B_emoref | 3.56 | 0.01856 | 0.1534 | 1.2863 | 99.9 | 13.6 | 27.9 |
| happiness | goal_C_best | 3.08 | 0.0193 | 0.1502 | 1.1442 | 99.9 | 12.3 | 24.9 |
| anger | anger_A_baseline | 4.28 | 0.04927 | 0.387 | 1.6181 | 100.1 | 16.1 | 33.2 |
| anger | anger_B_emoref | 3.58 | 0.10009 | 0.8908 | 1.377 | 245.0 | 26.5 | 27.9 |
| anger | anger_C_best | 3.54 | 0.11366 | 0.968 | 1.3353 | 247.3 | 17.2 | 27.1 |
| sadness | sad_A_baseline | 2.26 | 0.08244 | 0.7415 | 1.1662 | 232.9 | 18.6 | 18.0 |
| sadness | sad_B_emoref | 3.12 | 0.06346 | 0.4385 | 2.1991 | 79.2 | 92.0 | 25.4 |
| sadness | sad_C_best | 2.92 | 0.0654 | 0.5065 | 2.265 | 72.8 | 101.6 | 24.0 |
| fear | fear_A_baseline | 3.64 | 0.08142 | 0.5132 | 2.2663 | 73.5 | 18.8 | 29.2 |
| fear | fear_B_emoref | 4.18 | 0.10201 | 0.6848 | 2.5388 | 177.9 | 22.8 | 35.4 |
| fear | fear_C_best | 7.62 | 0.09333 | 0.7929 | 2.4927 | 181.2 | 24.7 | 61.6 |
| surprise | surprise_A_baseline | 4.66 | 0.07511 | 0.65 | 2.2169 | 184.6 | 22.4 | 39.1 |
| surprise | surprise_B_emoref | 3.06 | 0.06926 | 0.4176 | 2.1858 | 171.3 | 25.7 | 24.4 |
| surprise | surprise_C_best | 2.94 | 0.06889 | 0.3544 | 1.8906 | 158.6 | 12.6 | 24.1 |
| neutral | neutral_A_baseline | 2.94 | 0.07298 | 0.5554 | 2.1918 | 155.7 | 14.5 | 23.3 |
| neutral | neutral_B_emoref | 3.38 | 0.10189 | 0.9943 | 1.5697 | 103.6 | 15.0 | 30.2 |
| happiness | goal_B_female_emoref | 2.5 | 0.08799 | 0.6512 | 1.6094 | 251.0 | 19.2 | 20.4 |
| happiness | char_male_happy | 3.26 | 0.16545 | 1.0 | 2.0122 | 85.8 | 38.9 | 35.5 |
| sadness | char_male_sad | 2.86 | 0.11982 | 1.0 | 1.9554 | 82.4 | 17.2 | 31.8 |

## A vs B vs C expressiveness change (per emotion)

- **happiness**: B vs A logRMS-std -26%, F0-IQR -76%, RMS -88% | C vs A logRMS-std -34%, F0-IQR -78%, RMS -87%
- **anger**: B vs A logRMS-std -15%, F0-IQR +65%, RMS +103% | C vs A logRMS-std -17%, F0-IQR +7%, RMS +131%
- **sadness**: B vs A logRMS-std +89%, F0-IQR +395%, RMS -23% | C vs A logRMS-std +94%, F0-IQR +446%, RMS -21%
- **fear**: B vs A logRMS-std +12%, F0-IQR +21%, RMS +25% | C vs A logRMS-std +10%, F0-IQR +31%, RMS +15%
- **surprise**: B vs A logRMS-std -1%, F0-IQR +15%, RMS -8% | C vs A logRMS-std -15%, F0-IQR -44%, RMS -8%
- **neutral**: B vs A logRMS-std -28%, F0-IQR +3%, RMS +40%

## Dataset inspection (ShEMO)

```json
{
 "female": {
  "zip": "shemo_female.zip",
  "zip_mb": 374.4,
  "wav_files": 1263,
  "labelled_files": 1263,
  "speakers": 31,
  "per_emotion": {
   "anger": 455,
   "fear": 22,
   "happiness": 111,
   "neutral": 284,
   "sadness": 271,
   "surprise": 120
  }
 },
 "male": {
  "zip": "shemo_male.zip",
  "zip_mb": 496.6,
  "wav_files": 1737,
  "labelled_files": 1737,
  "speakers": 56,
  "per_emotion": {
   "anger": 604,
   "fear": 16,
   "happiness": 90,
   "neutral": 744,
   "sadness": 178,
   "surprise": 105
  }
 }
}
```

HF sharif_emotional_speech_dataset inspection:

```json
{
 "repo": "pariajm/sharif_emotional_speech_dataset",
 "file_count": 3,
 "sample_files": [
  ".gitattributes",
  "README.md",
  "shemo.json"
 ],
 "extensions": {
  "gitattributes": 1,
  "md": 1,
  "json": 1
 }
}
```

## Selected reference clips (ShEMO filenames; audio NOT redistributed)

- female_happiness: `F14H02.wav` stats={'duration_s': 2.118, 'sample_rate': 24000, 'rms': 0.06971, 'rms_db': -23.1, 'peak': 0.4964, 'logrms_std': 1.8074}
- female_anger: `F04A13.wav` stats={'duration_s': 2.066, 'sample_rate': 24000, 'rms': 0.06864, 'rms_db': -23.3, 'peak': 0.3635, 'logrms_std': 1.8746}
- male_happiness: `M11H03.wav` stats={'duration_s': 2.452, 'sample_rate': 24000, 'rms': 0.06835, 'rms_db': -23.3, 'peak': 0.527, 'logrms_std': 1.7295}
- male_anger: `M03A17.wav` stats={'duration_s': 2.503, 'sample_rate': 24000, 'rms': 0.07059, 'rms_db': -23.0, 'peak': 0.4672, 'logrms_std': 1.7727}
- male_sadness: `M04S09.wav` stats={'duration_s': 4.002, 'sample_rate': 24000, 'rms': 0.06625, 'rms_db': -23.6, 'peak': 0.6658, 'logrms_std': 3.4853}
- male_fear: `M07F02.wav` stats={'duration_s': 5.232, 'sample_rate': 24000, 'rms': 0.06555, 'rms_db': -23.7, 'peak': 0.7257, 'logrms_std': 3.1081}
- male_surprise: `M03W04.wav` stats={'duration_s': 2.545, 'sample_rate': 24000, 'rms': 0.06807, 'rms_db': -23.3, 'peak': 0.4025, 'logrms_std': 3.237}
- male_neutral: `M02N02.wav` stats={'duration_s': 4.706, 'sample_rate': 24000, 'rms': 0.06591, 'rms_db': -23.6, 'peak': 0.445, 'logrms_std': 1.8516}

## Limitations
- ShEMO clips are radio-play excerpts (semi-natural); a clip may contain background/noise or another speaker - selection scored duration/loudness/dynamics only.
- Emotion reference changes voice identity to the dataset speaker; it is NOT the same character voice. Character-preservation is tested separately (char_male_*).
- F0/logRMS metrics quantify prosody/energy variation; the final judge of 'feeling' is listening to the WAVs.
- ShEMO: no LICENSE file in repo; paper states free for academic use. Dataset audio was used only as transient conditioning input on the runner and is not included here.
