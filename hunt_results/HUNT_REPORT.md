# Round 3 — voice hunt (engine x ref x seed), real audio

Rounds 1-2 were rejected by ear. This grid changes engine, reference and seed — user picks by listening.
EXP = Persian-Expressive fine-tune ckpt. BASE = stock Chatterbox Multilingual, language_id=fa.
All outputs peak-normalized to 0.95. Score is a rough expressiveness proxy ONLY — ears decide.

## Repo refs discovered
- samples/01_mana_cinema.wav — F0 222.8 Hz, dur 9.39s, RMS -21.9 dB, logRMS-std 1.9789 — male_candidate=False
- samples/02_tahami_long_ezafe.wav — F0 84.2 Hz, dur 29.811s, RMS -14.6 dB, logRMS-std 2.566 — male_candidate=True
- samples/03_medghalchi_epic.wav — F0 80.6 Hz, dur 9.319s, RMS -16.6 dB, logRMS-std 1.3783 — male_candidate=True
- samples/04_yakideh_drama.wav — F0 78.5 Hz, dur 7.195s, RMS -18.4 dB, logRMS-std 1.6 — male_candidate=True
- samples/05_shokoofandeh_expressive.wav — F0 160.8 Hz, dur 8.354s, RMS -15.2 dB, logRMS-std 2.1363 — male_candidate=False
- samples/06_conversational_numbers.wav — F0 125.4 Hz, dur 9.429s, RMS -17.2 dB, logRMS-std 2.6267 — male_candidate=True

## goal
| file | eng | ref | seed | dur | RMS dB | logRMS-std | F0 | IQR% | score |
|---|---|---|---|---|---|---|---|---|---|
| EXP_06_conversational_numbers_goal_s7.wav | EXP | 06_conversational_numbers | 7 | 3.1 | -17.8 | 2.476 | 133.1 | 31.3 | 3.102 |
| EXP_04_yakideh_drama_goal_s7.wav | EXP | 04_yakideh_drama | 7 | 3.38 | -16.3 | 1.8167 | 74.9 | 58.9 | 2.995 |
| EXP_06_conversational_numbers_goal_s42.wav | EXP | 06_conversational_numbers | 42 | 3.26 | -17.1 | 2.3852 | 124.4 | 27.1 | 2.927 |
| EXP_02_tahami_long_ezafe_goal_s7.wav | EXP | 02_tahami_long_ezafe | 7 | 3.72 | -15.3 | 1.94 | 81.4 | 35.0 | 2.64 |
| EXP_02_tahami_long_ezafe_goal_s42.wav | EXP | 02_tahami_long_ezafe | 42 | 3.28 | -13.9 | 1.7937 | 83.2 | 25.8 | 2.31 |
| EXP_04_yakideh_drama_goal_s42.wav | EXP | 04_yakideh_drama | 42 | 3.1 | -17.0 | 1.7319 | 86.2 | 20.3 | 2.138 |
Top by score: EXP_06_conversational_numbers_goal_s7.wav — but pick by ear.

## surprise
| file | eng | ref | seed | dur | RMS dB | logRMS-std | F0 | IQR% | score |
|---|---|---|---|---|---|---|---|---|---|
| EXP_06_conversational_numbers_surprise_s7.wav | EXP | 06_conversational_numbers | 7 | 2.7 | -19.9 | 2.3374 | 115.0 | 36.1 | 3.059 |
| EXP_06_conversational_numbers_surprise_s42.wav | EXP | 06_conversational_numbers | 42 | 2.86 | -19.8 | 2.401 | 117.1 | 28.1 | 2.963 |
| EXP_02_tahami_long_ezafe_surprise_s42.wav | EXP | 02_tahami_long_ezafe | 42 | 3.36 | -15.0 | 2.0089 | 79.8 | 33.1 | 2.671 |
| EXP_04_yakideh_drama_surprise_s7.wav | EXP | 04_yakideh_drama | 7 | 3.26 | -16.7 | 1.7592 | 80.5 | 40.7 | 2.573 |
| EXP_04_yakideh_drama_surprise_s42.wav | EXP | 04_yakideh_drama | 42 | 3.02 | -17.4 | 1.6866 | 82.3 | 41.6 | 2.519 |
| EXP_02_tahami_long_ezafe_surprise_s7.wav | EXP | 02_tahami_long_ezafe | 7 | 3.16 | -15.4 | 1.6479 | 79.9 | 33.8 | 2.324 |
Top by score: EXP_06_conversational_numbers_surprise_s7.wav — but pick by ear.

## anger
| file | eng | ref | seed | dur | RMS dB | logRMS-std | F0 | IQR% | score |
|---|---|---|---|---|---|---|---|---|---|
| EXP_06_conversational_numbers_anger_s7.wav | EXP | 06_conversational_numbers | 7 | 3.5 | -17.8 | 2.4291 | 135.6 | 32.2 | 3.073 |
| EXP_06_conversational_numbers_anger_s42.wav | EXP | 06_conversational_numbers | 42 | 3.54 | -17.5 | 2.5167 | 134.3 | 26.5 | 3.047 |
| EXP_04_yakideh_drama_anger_s42.wav | EXP | 04_yakideh_drama | 42 | 4.06 | -17.8 | 2.1283 | 91.0 | 44.0 | 3.008 |
| EXP_02_tahami_long_ezafe_anger_s7.wav | EXP | 02_tahami_long_ezafe | 7 | 4.04 | -13.6 | 1.8271 | 86.6 | 47.4 | 2.775 |
| EXP_04_yakideh_drama_anger_s7.wav | EXP | 04_yakideh_drama | 7 | 3.86 | -17.9 | 1.9051 | 84.2 | 31.9 | 2.543 |
| EXP_02_tahami_long_ezafe_anger_s42.wav | EXP | 02_tahami_long_ezafe | 42 | 4.04 | -15.6 | 1.7806 | 83.9 | 22.7 | 2.235 |
Top by score: EXP_06_conversational_numbers_anger_s7.wav — but pick by ear.

## Failed jobs
- BASE_06_conversational_numbers_goal_s42.wav: FAILED ValueError: Unsupported language_id 'fa'. Supported languages: ar, da, de, el, en, es, fi, fr, he, hi, it, ja, ko, ms, nl, no, pl, pt, ru, sv, sw, tr, zh
- BASE_06_conversational_numbers_goal_s7.wav: FAILED ValueError: Unsupported language_id 'fa'. Supported languages: ar, da, de, el, en, es, fi, fr, he, hi, it, ja, ko, ms, nl, no, pl, pt, ru, sv, sw, tr, zh
- BASE_06_conversational_numbers_surprise_s42.wav: FAILED ValueError: Unsupported language_id 'fa'. Supported languages: ar, da, de, el, en, es, fi, fr, he, hi, it, ja, ko, ms, nl, no, pl, pt, ru, sv, sw, tr, zh
- BASE_06_conversational_numbers_surprise_s7.wav: FAILED ValueError: Unsupported language_id 'fa'. Supported languages: ar, da, de, el, en, es, fi, fr, he, hi, it, ja, ko, ms, nl, no, pl, pt, ru, sv, sw, tr, zh
- BASE_06_conversational_numbers_anger_s42.wav: FAILED ValueError: Unsupported language_id 'fa'. Supported languages: ar, da, de, el, en, es, fi, fr, he, hi, it, ja, ko, ms, nl, no, pl, pt, ru, sv, sw, tr, zh
- BASE_06_conversational_numbers_anger_s7.wav: FAILED ValueError: Unsupported language_id 'fa'. Supported languages: ar, da, de, el, en, es, fi, fr, he, hi, it, ja, ko, ms, nl, no, pl, pt, ru, sv, sw, tr, zh
- BASE_02_tahami_long_ezafe_goal_s42.wav: FAILED ValueError: Unsupported language_id 'fa'. Supported languages: ar, da, de, el, en, es, fi, fr, he, hi, it, ja, ko, ms, nl, no, pl, pt, ru, sv, sw, tr, zh
- BASE_02_tahami_long_ezafe_goal_s7.wav: FAILED ValueError: Unsupported language_id 'fa'. Supported languages: ar, da, de, el, en, es, fi, fr, he, hi, it, ja, ko, ms, nl, no, pl, pt, ru, sv, sw, tr, zh
- BASE_02_tahami_long_ezafe_surprise_s42.wav: FAILED ValueError: Unsupported language_id 'fa'. Supported languages: ar, da, de, el, en, es, fi, fr, he, hi, it, ja, ko, ms, nl, no, pl, pt, ru, sv, sw, tr, zh
- BASE_02_tahami_long_ezafe_surprise_s7.wav: FAILED ValueError: Unsupported language_id 'fa'. Supported languages: ar, da, de, el, en, es, fi, fr, he, hi, it, ja, ko, ms, nl, no, pl, pt, ru, sv, sw, tr, zh
- BASE_02_tahami_long_ezafe_anger_s42.wav: FAILED ValueError: Unsupported language_id 'fa'. Supported languages: ar, da, de, el, en, es, fi, fr, he, hi, it, ja, ko, ms, nl, no, pl, pt, ru, sv, sw, tr, zh
- BASE_02_tahami_long_ezafe_anger_s7.wav: FAILED ValueError: Unsupported language_id 'fa'. Supported languages: ar, da, de, el, en, es, fi, fr, he, hi, it, ja, ko, ms, nl, no, pl, pt, ru, sv, sw, tr, zh
- BASE_04_yakideh_drama_goal_s42.wav: FAILED ValueError: Unsupported language_id 'fa'. Supported languages: ar, da, de, el, en, es, fi, fr, he, hi, it, ja, ko, ms, nl, no, pl, pt, ru, sv, sw, tr, zh
- BASE_04_yakideh_drama_goal_s7.wav: FAILED ValueError: Unsupported language_id 'fa'. Supported languages: ar, da, de, el, en, es, fi, fr, he, hi, it, ja, ko, ms, nl, no, pl, pt, ru, sv, sw, tr, zh
- BASE_04_yakideh_drama_surprise_s42.wav: FAILED ValueError: Unsupported language_id 'fa'. Supported languages: ar, da, de, el, en, es, fi, fr, he, hi, it, ja, ko, ms, nl, no, pl, pt, ru, sv, sw, tr, zh
- BASE_04_yakideh_drama_surprise_s7.wav: FAILED ValueError: Unsupported language_id 'fa'. Supported languages: ar, da, de, el, en, es, fi, fr, he, hi, it, ja, ko, ms, nl, no, pl, pt, ru, sv, sw, tr, zh
- BASE_04_yakideh_drama_anger_s42.wav: FAILED ValueError: Unsupported language_id 'fa'. Supported languages: ar, da, de, el, en, es, fi, fr, he, hi, it, ja, ko, ms, nl, no, pl, pt, ru, sv, sw, tr, zh
- BASE_04_yakideh_drama_anger_s7.wav: FAILED ValueError: Unsupported language_id 'fa'. Supported languages: ar, da, de, el, en, es, fi, fr, he, hi, it, ja, ko, ms, nl, no, pl, pt, ru, sv, sw, tr, zh

Total runtime: 415.1s