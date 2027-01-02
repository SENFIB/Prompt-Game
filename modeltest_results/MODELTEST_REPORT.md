# Round 4 — new Persian models (real audio)

Chatterbox rounds 1-3 rejected by ear. This round: Sokhan-goo (F5-TTS Persian fine-tune, phoneme input, zero-shot cloning) and pocket-tts-farsi-v2 ONNX (973h Persian training, <=5s voice prompts). Same cast lines as before.
Engines: {"Sokhan-goo": "FAILED ModuleNotFoundError: No module named 'torch'", "pocket-tts-farsi-v2-onnx": "OK"}

## Cast refs
- MAIN: samples/02_tahami_long_ezafe.wav — whisper transcript: 
- CO: samples/04_yakideh_drama.wav — whisper transcript: 
- FEM: samples/01_mana_cinema.wav — whisper transcript: 

| file | engine | char | tag | dur(s) | RMS dB | logRMS-std | F0 | IQR% | gen(s) |
|---|---|---|---|---|---|---|---|---|---|
| PKB_MAIN_goal.wav | pocket-tts-farsi-v2-onnx/builtin | MAIN | goal | 4.576 | -16.2 | 5.2144 | 104.6 | 16.9 | 7.0 |
| PKB_MAIN_anger.wav | pocket-tts-farsi-v2-onnx/builtin | MAIN | anger | 3.639 | -16.8 | 3.7685 | 112.8 | 33.2 | 2.7 |
| PKB_MAIN_kickoff.wav | pocket-tts-farsi-v2-onnx/builtin | MAIN | kickoff | 4.719 | -15.9 | 3.4551 | 123.0 | 50.9 | 3.1 |
| PKB_CO_surprise.wav | pocket-tts-farsi-v2-onnx/builtin | CO | surprise | 3.625 | -15.4 | 3.8715 | 110.8 | 59.8 | 2.4 |
| PKB_CO_fear.wav | pocket-tts-farsi-v2-onnx/builtin | CO | fear | 7.342 | -18.6 | 3.9412 | 85.5 | 20.4 | 8.8 |
| PKB_FEM_sad.wav | pocket-tts-farsi-v2-onnx/builtin | FEM | sad | 3.373 | -16.5 | 3.9043 | 244.7 | 29.1 | 3.3 |
| PKB_FEM_analysis.wav | pocket-tts-farsi-v2-onnx/builtin | FEM | analysis | 4.147 | -14.8 | 1.6783 | 270.4 | 25.7 | 2.4 |
| PKC_MAIN_goal.wav | pocket-tts-farsi-v2-onnx/cloned | MAIN | goal | 4.593 | -13.7 | 5.3923 | 104.7 | 49.8 | 3.3 |
| PKC_MAIN_anger.wav | pocket-tts-farsi-v2-onnx/cloned | MAIN | anger | 4.385 | -14.0 | 3.6837 | 114.5 | 37.3 | 2.2 |
| PKC_MAIN_kickoff.wav | pocket-tts-farsi-v2-onnx/cloned | MAIN | kickoff | 4.84 | -12.8 | 3.6232 | 106.8 | 34.0 | 2.4 |
| PKC_CO_surprise.wav | pocket-tts-farsi-v2-onnx/cloned | CO | surprise | 3.156 | -18.2 | 3.9623 | 70.2 | 15.8 | 2.1 |
| PKC_CO_fear.wav | pocket-tts-farsi-v2-onnx/cloned | CO | fear | 6.265 | -20.0 | 4.1229 | 76.6 | 20.7 | 6.5 |
| PKC_FEM_sad.wav | pocket-tts-farsi-v2-onnx/cloned | FEM | sad | 3.397 | -15.9 | 3.9276 | 215.2 | 63.4 | 4.3 |
| PKC_FEM_analysis.wav | pocket-tts-farsi-v2-onnx/cloned | FEM | analysis | 4.507 | -17.8 | 1.5132 | 236.2 | 48.5 | 6.7 |

## Licenses / notes
- Sokhan-goo card states MIT (base F5-TTS weights upstream are CC-BY-NC; verify before any commercial use).
- pocket-tts-farsi-v2 weights: CC-BY-NC-4.0 (non-commercial).
- Metrics are loudness/pitch proxies only — the user's ears decide (previous rounds proved this).
- Total runtime: 82.0s