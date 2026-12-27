# Round 4 — new Persian models (real audio)

Chatterbox rounds 1-3 rejected by ear. This round: Sokhan-goo (F5-TTS Persian fine-tune, phoneme input, zero-shot cloning) and pocket-tts-farsi-v2 ONNX (973h Persian training, <=5s voice prompts). Same cast lines as before.
Engines: {"Sokhan-goo": "FAILED ModuleNotFoundError: No module named 'torch'", "pocket-tts-farsi-v2-onnx": "ran but no ok files"}

## Cast refs
- MAIN: samples/02_tahami_long_ezafe.wav — whisper transcript: 
- CO: samples/04_yakideh_drama.wav — whisper transcript: 
- FEM: samples/01_mana_cinema.wav — whisper transcript: 

| file | engine | char | tag | dur(s) | RMS dB | logRMS-std | F0 | IQR% | gen(s) |
|---|---|---|---|---|---|---|---|---|---|
| PKB_MAIN_goal.wav | pocket-tts-farsi-v2-onnx/builtin | MAIN | goal | FAILED ModuleNotFoundError: No module named 'typer' | | | | | |
| PKB_MAIN_anger.wav | pocket-tts-farsi-v2-onnx/builtin | MAIN | anger | FAILED ModuleNotFoundError: No module named 'typer' | | | | | |
| PKB_MAIN_kickoff.wav | pocket-tts-farsi-v2-onnx/builtin | MAIN | kickoff | FAILED ModuleNotFoundError: No module named 'typer' | | | | | |
| PKB_CO_surprise.wav | pocket-tts-farsi-v2-onnx/builtin | CO | surprise | FAILED ModuleNotFoundError: No module named 'typer' | | | | | |
| PKB_CO_fear.wav | pocket-tts-farsi-v2-onnx/builtin | CO | fear | FAILED ModuleNotFoundError: No module named 'typer' | | | | | |
| PKB_FEM_sad.wav | pocket-tts-farsi-v2-onnx/builtin | FEM | sad | FAILED ModuleNotFoundError: No module named 'typer' | | | | | |
| PKB_FEM_analysis.wav | pocket-tts-farsi-v2-onnx/builtin | FEM | analysis | FAILED ModuleNotFoundError: No module named 'typer' | | | | | |
| PKC_MAIN_goal.wav | pocket-tts-farsi-v2-onnx/cloned | MAIN | goal | FAILED ModuleNotFoundError: No module named 'typer' | | | | | |
| PKC_MAIN_anger.wav | pocket-tts-farsi-v2-onnx/cloned | MAIN | anger | FAILED ModuleNotFoundError: No module named 'typer' | | | | | |
| PKC_MAIN_kickoff.wav | pocket-tts-farsi-v2-onnx/cloned | MAIN | kickoff | FAILED ModuleNotFoundError: No module named 'typer' | | | | | |
| PKC_CO_surprise.wav | pocket-tts-farsi-v2-onnx/cloned | CO | surprise | FAILED ModuleNotFoundError: No module named 'typer' | | | | | |
| PKC_CO_fear.wav | pocket-tts-farsi-v2-onnx/cloned | CO | fear | FAILED ModuleNotFoundError: No module named 'typer' | | | | | |
| PKC_FEM_sad.wav | pocket-tts-farsi-v2-onnx/cloned | FEM | sad | FAILED ModuleNotFoundError: No module named 'typer' | | | | | |
| PKC_FEM_analysis.wav | pocket-tts-farsi-v2-onnx/cloned | FEM | analysis | FAILED ModuleNotFoundError: No module named 'typer' | | | | | |

## Licenses / notes
- Sokhan-goo card states MIT (base F5-TTS weights upstream are CC-BY-NC; verify before any commercial use).
- pocket-tts-farsi-v2 weights: CC-BY-NC-4.0 (non-commercial).
- Metrics are loudness/pitch proxies only — the user's ears decide (previous rounds proved this).
- Total runtime: 8.2s