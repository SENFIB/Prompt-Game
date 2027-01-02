# Round 2 — fixed cast emotional test (real audio)

Casting: MAIN = fixed deep male commentator; CO = fixed second male; FEM = fixed female (occasional).
Same ref clip per character for ALL its lines; emotion driven by parameters only.
Outputs peak-normalized to 0.95. Metrics: logRMS-std (energy dynamics), F0 IQR% (pitch variation).

## Cast refs
```json
{
 "MAIN": {
  "source": "checkpoint repo sample",
  "hf_file": "samples/03_medghalchi_epic.wav",
  "path": "/home/runner/.cache/huggingface/hub/models--ramin-mahmoodi--Chatterbox-Persian-Expressive/snapshots/db2ce3243b6e93af0b3e44bda1287cb530731a24/samples/03_medghalchi_epic.wav",
  "stats": {
   "duration_s": 9.319,
   "sample_rate": 24000,
   "rms": 0.14763,
   "rms_db": -16.6,
   "peak": 0.9,
   "logrms_std": 1.3783
  },
  "f0_median_hz": 80.6,
  "f0_iqr_pct": 21.3
 },
 "FEM": {
  "source": "checkpoint repo sample",
  "hf_file": "samples/05_shokoofandeh_expressive.wav",
  "path": "/home/runner/.cache/huggingface/hub/models--ramin-mahmoodi--Chatterbox-Persian-Expressive/snapshots/db2ce3243b6e93af0b3e44bda1287cb530731a24/samples/05_shokoofandeh_expressive.wav",
  "stats": {
   "duration_s": 8.354,
   "sample_rate": 24000,
   "rms": 0.17351,
   "rms_db": -15.2,
   "peak": 0.9,
   "logrms_std": 2.1363
  },
  "f0_median_hz": 160.8,
  "f0_iqr_pct": 21.1
 },
 "CO": {
  "source": "ShEMO fixed speaker (conditioning only, not redistributed)",
  "speaker": "M46",
  "file": "M46N01.wav",
  "stats": {
   "duration_s": 6.202,
   "sample_rate": 22050,
   "rms": 0.06524,
   "rms_db": -23.7,
   "peak": 0.6775,
   "logrms_std": 2.2173
  },
  "f0": {
   "f0_median_hz": 117.3,
   "f0_iqr_pct": 45.6
  }
 }
}
```

| file | char | emotion | exagg | dur(s) | RMS dB | logRMS-std | F0 med | F0 IQR% | score |
|---|---|---|---|---|---|---|---|---|---|
| MAIN_goal_v1.wav | MAIN | happiness | 0.7 | 3.82 | -16.6 | 1.8492 | 89.1 | 32.5 | 2.499 |
| MAIN_goal_v2.wav | MAIN | happiness | 0.85 | 3.9 | -16.9 | 1.733 | 88.8 | 34.1 | 2.415 |
| MAIN_goal_v3.wav | MAIN | happiness | 1.0 | 3.82 | -16.5 | 1.6089 | 86.0 | 22.8 | 2.065 |
| MAIN_anger.wav | MAIN | anger | 0.8 | 4.02 | -16.5 | 1.864 | 84.9 | 37.6 | 2.616 |
| MAIN_kickoff.wav | MAIN | neutral | 0.35 | 4.38 | -17.4 | 1.7162 | 79.4 | 18.2 | 2.08 |
| CO_surprise_v1.wav | CO | surprise | 0.7 | 2.76 | -17.8 | 1.7295 | 103.4 | 15.3 | 2.035 |
| CO_surprise_v2.wav | CO | surprise | 0.85 | 2.72 | -16.9 | 1.7307 | 110.8 | 29.7 | 2.325 |
| CO_surprise_v3.wav | CO | surprise | 1.0 | 2.8 | -17.2 | 1.8195 | 121.3 | 31.4 | 2.447 |
| CO_fear.wav | CO | fear | 0.75 | 3.92 | -19.8 | 2.026 | 115.0 | 20.1 | 2.428 |
| FEM_fem_goal_react.wav | FEM | happiness | 0.7 | 3.66 | -15.2 | 2.2471 | 146.7 | 19.6 | 2.639 |
| FEM_fem_sad.wav | FEM | sadness | 0.55 | 3.42 | -14.5 | 2.2095 | 152.1 | 28.5 | 2.779 |
| FEM_fem_analysis.wav | FEM | neutral | 0.35 | 5.58 | -13.7 | 2.0513 | 149.9 | 12.1 | 2.293 |

Best goal variant (metrics): MAIN_goal_v1.wav — listening decides.
Best surprise variant (metrics): CO_surprise_v3.wav — listening decides.

## Round 1 comparison (goal line)
- R1 goal_A_baseline: logRMS-std 1.738, F0 IQR 56.5%, RMS -16.3 dB (default voice, not a character)
- R1 goal_B_emoref (male happy ref): logRMS-std 1.286, F0 IQR 13.6%, RMS -34.6 dB (quiet/flat - FAILED)
- R1 goal_C_best: logRMS-std 1.144, F0 IQR 12.3%, RMS -34.3 dB (quiet/flat - FAILED)
- R1 char_male_happy: logRMS-std 2.012, F0 IQR 38.9%, RMS -15.6 dB, F0 85.8 Hz

## Notes
- ShEMO: no LICENSE file in repo; paper states free academic use. Audio used only as transient conditioning on the runner; not included in outputs.
- Fixed-cast refs keep identity; expression comes from exaggeration/cfg/temperature + text. Final judge of 'feeling' is listening.
- Total runtime: 342.9s