# Stage 2 metrics — Vevo-Style emotion conversion of Stage-1 Chatterbox WAVs

| file | target | dur(s) | dur_ratio | RMS dB | logRMS-std | F0 | F0 IQR% | ASR F1 | SECS | gen(s) |
|---|---|---|---|---|---|---|---|---|---|---|
| MAIN_anger.wav | anger | FAILED ImportError: TorchCodec is required for save_with_torchcodec. Please inst | | | | | | | | |
| MAIN_extreme_anger.wav | extreme_anger | FAILED ImportError: TorchCodec is required for save_with_torchcodec. Please inst | | | | | | | | |
| MAIN_urgent_aggressive.wav | urgent_aggressive | FAILED ImportError: TorchCodec is required for save_with_torchcodec. Please inst | | | | | | | | |
| MAIN_happiness.wav | happiness | FAILED ImportError: TorchCodec is required for save_with_torchcodec. Please inst | | | | | | | | |
| MAIN_excitement.wav | excitement | FAILED ImportError: TorchCodec is required for save_with_torchcodec. Please inst | | | | | | | | |
| MAIN_fear.wav | fear | FAILED ImportError: TorchCodec is required for save_with_torchcodec. Please inst | | | | | | | | |
| MAIN_anxiety_panic.wav | anxiety_panic | FAILED ImportError: TorchCodec is required for save_with_torchcodec. Please inst | | | | | | | | |
| MAIN_sadness.wav | sadness | FAILED ImportError: TorchCodec is required for save_with_torchcodec. Please inst | | | | | | | | |
| MAIN_surprise.wav | surprise | FAILED ImportError: TorchCodec is required for save_with_torchcodec. Please inst | | | | | | | | |
| MAIN_confidence.wav | confidence | FAILED ImportError: TorchCodec is required for save_with_torchcodec. Please inst | | | | | | | | |
| FEM_anger.wav | anger | FAILED ImportError: TorchCodec is required for save_with_torchcodec. Please inst | | | | | | | | |
| FEM_happiness.wav | happiness | FAILED ImportError: TorchCodec is required for save_with_torchcodec. Please inst | | | | | | | | |

Comparison order: ['neutral(original)']
Errors: [{"stage": "speaker_sim", "error": "ImportError: TorchCodec is required for load_with_torchcodec. Please install torchcodec to use this function.", "traceback_tail": "^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^\n  File \"/home/runner/work/Prompt-Game/Prompt-Game/scripts/evc_stage2.py\", line 349, in <dictcomp>\n    src_emb = {c: emb(p) for c, p in srcs.items() if p.exists()}\n                  ^^^^^^\n  File \"/home/runner/work/Prompt-Game/Prompt-Game/scripts/evc_stage2.py\", line 342, in emb\n    y, sr = torchaudio.load(str(p))\n            ^^^^^^^^^^^^^^^^^^^^^^^\n  File \"/tmp/venv_vevo/lib/python3.11/site-packages/torchaudio/__init__.py\", line 86, in load\n    return load_with_torchcodec(\n           ^^^^^^^^^^^^^^^^^^^^^\n  File \"/tmp/venv_vevo/lib/python3.11/site-packages/torchaudio