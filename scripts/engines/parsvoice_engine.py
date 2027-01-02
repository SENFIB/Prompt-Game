#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
parsvoice_engine.py — موتور جایگزین: ParsVoice-XTTS (XTTS-v2 فاین‌تون فارسی).

مدل: MohammadJRanjbar/parsvoice-xtts-v2 — فاین‌تون Coqui XTTS-v2 روی کورپوس
۲۲۰۰ ساعته ParsVoice (EMNLP 2026 paper: ParsVoice). کلونینگ صفرشات با رفرنس
۶ تا ۱۵ ثانیه‌ای؛ احساس/سبک از رفرنس و نقطه‌گذاری متن منتقل می‌شود (Emotion and
style transfer by cloning در XTTS). MOS طبیعی‌بودن گزارش‌شده مقاله: 3.60/5.
وزن‌ها فقط در کش HF رانر دانلود می‌شوند؛ هرگز در ریپو کپی نمی‌شوند.
دو راه بارگذاری امتحان می‌شود: ۱) API مستقیم Xtts ۲) TTS.api — هرکدام که کار کرد
در گزارش ثبت می‌شود.
"""
import os

HF_REPO = "MohammadJRanjbar/parsvoice-xtts-v2"
REF_REPO = "ramin-mahmoodi/Chatterbox-Persian-Expressive"  # فقط برای فایل‌های رفرنس صوتی دوبلورها


class ParsVoiceEngine:
    def __init__(self):
        self._model = None
        self._config = None
        self._api = None
        self.mode = None
        self.model_dir = None

    def load(self):
        if self._model is not None or self._api is not None:
            return
        from huggingface_hub import snapshot_download
        self.model_dir = snapshot_download(repo_id=HF_REPO)
        print("model dir:", self.model_dir)
        print("files:", sorted(os.listdir(self.model_dir)), flush=True)
        errors = []
        # استراتژی ۱: API مستقیم Xtts
        try:
            from TTS.tts.configs.xtts_config import XttsConfig
            from TTS.tts.models.xtts import Xtts
            cfg_path = os.path.join(self.model_dir, "config.json")
            config = XttsConfig()
            config.load_json(cfg_path)
            model = Xtts.init_from_config(config)
            model.load_checkpoint(config, checkpoint_dir=self.model_dir, eval=True)
            self._model, self._config, self.mode = model, config, "direct-Xtts"
            print("loaded via direct-Xtts", flush=True)
            return
        except Exception as e:
            errors.append(f"direct-Xtts failed: {e!r}")
            print(errors[-1], flush=True)
        # استراتژی ۲: TTS.api روی پوشه مدل
        try:
            from TTS.api import TTS
            self._api = TTS(model_path=self.model_dir)
            self.mode = "TTS-api"
            print("loaded via TTS-api", flush=True)
            return
        except Exception as e:
            errors.append(f"TTS-api failed: {e!r}")
            print(errors[-1], flush=True)
        raise RuntimeError("ParsVoice load failed | " + " | ".join(errors))

    def synthesize(self, text, out_wav, reference_wav):
        self.load()
        import soundfile as sf
        import numpy as np
        if self._model is not None:
            out = self._model.synthesize(text, self._config,
                                         speaker_wav=reference_wav, language="fa")
            wav = out["wav"]
            sr = int(out.get("sample_rate", 24000))
        else:
            wav = self._api.tts(text=text, speaker_wav=reference_wav, language="fa")
            sr = self._api.synthesizer.output_sample_rate
        x = np.asarray(wav, dtype="float32").squeeze()
        if len(x) == 0:
            raise RuntimeError("empty audio returned by model")
        peak = float(np.max(np.abs(x)))
        if peak > 0.89:
            x = x * (0.89 / peak)
        sf.write(out_wav, x, sr, subtype="PCM_16")
        return out_wav
