#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
chatterbox_engine.py — Chatterbox Persian Expressive با بارگذاری مستقیم از Hugging Face.

روش رسمی پشتیبانی‌شده (طبق README خود مدل):
  ۱) مدل پایه چندزبانه با from_pretrained بارگذاری می‌شود (وزن‌های پایه از
     ResembleAI/chatterbox در کش Hugging Face می‌آیند: T3 پایه، S3Gen، VE).
  ۲) چک‌پوینت فارسی فقط T3 را با hf_hub_download از مخزن اصلی
     ramin-mahmoodi/Chatterbox-Persian-Expressive کشیده و strict جایگزین می‌کند.
  ۳) تولید: generate(text, language_id=None, audio_prompt_path=ref, exaggeration=…)

نکته مهم: ‏from_pretrained("ramin-mahmoodi/Chatterbox-Persian-Expressive") کار نمی‌کند؛
این مخزن فقط یک فایل safetensors (چک‌پوینت T3) دارد و config/tokenizer ندارد.

وزن‌ها فقط در کش Hugging Face ‏(HF_HOME، پیش‌فرض ~/.cache/huggingface) ذخیره می‌شوند؛
هرگز داخل ریپو کپی نمی‌شوند. مخزن عمومی است (gated نیست)؛ توکن فقط اگر لازم شد
از env ‏HF_TOKEN خوانده می‌شود (کتابخانه hub خودش آن را می‌خواند).

تنوع صدا (مرد/زن/شخصیت): این مدل ذاتاً یک T3 است؛ هویت‌های متفاوت از
کلونینگ صفر-شات با فایل مرجع ۵ تا ۱۰ ثانیه‌ای هر شخصیت ساخته می‌شوند.
احساسات: تگ احساسی ندارد؛ شدت اجرا با exaggeration ‏(0.35 رسمی تا 0.70 نمایشی)
و لحن رفرنس کنترل می‌شود.
"""
import inspect
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

HF_REPO = "ramin-mahmoodi/Chatterbox-Persian-Expressive"
HF_FILE = "t3_fa_expressive.safetensors"
BASE_REPO = "ResembleAI/chatterbox"


def _pron(text):
    try:
        from engines import apply_pronunciation
        return apply_pronunciation(text)
    except Exception:
        return text


def audit_environment(probe_network=True):
    """گزارش سازگاری محیط: پایتون، تورچ، CUDA، رم، دیسک و دسترسی HF."""
    info = {}
    info["python"] = sys.version.split()[0]
    try:
        import torch
        info["torch"] = torch.__version__
        info["cuda_available"] = bool(torch.cuda.is_available())
        info["cuda_device"] = (torch.cuda.get_device_name(0)
                               if torch.cuda.is_available() else None)
    except Exception as e:
        info["torch"] = f"installed=False ({type(e).__name__})"
        info["cuda_available"] = False
    try:
        import chatterbox  # noqa: F401
        info["chatterbox"] = "installed"
    except Exception:
        info["chatterbox"] = "NOT installed"
    try:
        sc = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
        info["ram_gb"] = round(sc / 1e9, 1)
    except Exception:
        info["ram_gb"] = None
    import shutil
    du = shutil.disk_usage(HERE)
    info["disk_free_gb"] = round(du.free / 1e9, 1)
    info["hf_token_env_set"] = bool(os.environ.get("HF_TOKEN"))
    info["hf_home"] = os.environ.get("HF_HOME", "~/.cache/huggingface")
    if probe_network:
        try:
            from huggingface_hub import HfApi
            HfApi().repo_info(HF_REPO, timeout=10)
            info["hf_network"] = "reachable"
        except Exception as e:
            info["hf_network"] = f"BLOCKED ({type(e).__name__}: {e})"[:160]
    return info


class ChatterboxPersianEngine:
    """بارگذاری مستقیم از HF؛ کش در HF_HOME. بدون کپی وزن در ریپو."""

    def __init__(self, device="auto"):
        self._device_arg = device
        self._model = None
        self.device = None

    def _resolve_device(self):
        if self._device_arg != "auto":
            return self._device_arg
        try:
            import torch
            return "cuda" if torch.cuda.is_available() else "cpu"
        except Exception:
            return "cpu"

    def load(self):
        if self._model is not None:
            return self._model
        import torch  # pip install torch (CUDA build recommended)
        from chatterbox.mtl_tts import ChatterboxMultilingualTTS
        from huggingface_hub import hf_hub_download
        from safetensors.torch import load_file

        self.device = self._resolve_device()
        # ۱) پایه چندزبانه (وزن‌های پایه از ResembleAI/chatterbox → کش HF)
        model = ChatterboxMultilingualTTS.from_pretrained(device=self.device)
        # ۲) چک‌پوینت فارسی T3 مستقیم از مخزن اصلی (کش HF؛ توکن از env ‏HF_TOKEN)
        ckpt = hf_hub_download(repo_id=HF_REPO, filename=HF_FILE)
        sd = load_file(ckpt, device="cpu")
        sd = {k: v for k, v in sd.items() if not k.startswith("patched_model.")}
        model.t3.load_state_dict(sd, strict=True)
        model.t3.eval()
        self._model = model
        return model

    def synthesize(self, text, out_wav, reference_wav=None, exaggeration=0.55,
                   cfg_weight=0.50, temperature=0.60, repetition_penalty=1.6,
                   min_p=0.05, seed=None):
        model = self.load()
        if seed is not None:
            import torch
            torch.manual_seed(int(seed))
        kwargs = dict(
            language_id=None,               # اجباری برای این چک‌پوینت فارسی
            audio_prompt_path=reference_wav,
            exaggeration=float(exaggeration),
            cfg_weight=float(cfg_weight),
            temperature=float(temperature),
            repetition_penalty=float(repetition_penalty),
            min_p=float(min_p),
        )
        try:  # فقط پارامترهای پشتیبانی‌شده نسخه نصب‌شده ارسال شود
            params = inspect.signature(model.generate).parameters
            kwargs = {k: v for k, v in kwargs.items() if k in params}
        except Exception:
            pass
        wav = model.generate(_pron(text), **kwargs)
        import soundfile as sf
        x = wav.squeeze().cpu().numpy().astype("float32")
        sf.write(out_wav, x, 24000)
        return out_wav


if __name__ == "__main__":
    a = sys.argv
    if len(a) >= 2 and a[1] == "--audit":
        import json
        print(json.dumps(audit_environment(), ensure_ascii=False, indent=1))
        raise SystemExit(0)
    if len(a) < 4:
        print("usage: chatterbox_engine.py --audit")
        print("       chatterbox_engine.py \"متن فارسی\" out.wav [--ref ref.wav] [--exaggeration 0.55]")
        raise SystemExit(1)
    eng = ChatterboxPersianEngine()
    kw = {}
    if "--ref" in a:
        kw["reference_wav"] = a[a.index("--ref") + 1]
    if "--exaggeration" in a:
        kw["exaggeration"] = float(a[a.index("--exaggeration") + 1])
    eng.synthesize(a[1], a[2], **kw)
    print("OK", a[2])
