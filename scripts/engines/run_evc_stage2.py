#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
run_evc_stage2.py — مرحله ۲ درون‌پروسه‌ای: تبدیل احساس با Seed-VC v2.

نسخه قبلی برای هر تبدیل یک زیرپروسس inference_v2.py اجرا می‌کرد (بارگذاری
مجدد مدل روی CPU = بسیار کند). این نسخه مدل را یک‌بار با API خودِ Seed-VC
(inference_v2.load_v2_models + convert_voice_with_streaming) بارگذاری می‌کند و
همه تبدیل‌ها را در همان پروسه انجام می‌دهد؛ dtype روی CPU برابر float32 است
(نه float16 اجباری اسکریپت اصلی).
ورودی: WAVهای stage1؛ خروجی: WAVهای تبدیل‌شده (22050Hz) + stage2_manifest.json افزایشی.
"""
import argparse
import json
import os
import sys
import time

CONVERSIONS = [
    ("male", "anger", "ref_anger_male.wav", 0.92),
    ("male", "extreme_anger", "ref_extreme_anger_male.wav", 0.85),
    ("male", "happiness", "ref_happiness_male.wav", 0.95),
    ("male", "excitement", "ref_excitement_male.wav", 0.90),
    ("male", "fear", "ref_fear_male.wav", 1.00),
    ("male", "anxiety", "ref_anxiety_male.wav", 0.90),
    ("male", "sadness", "ref_sadness_male.wav", 1.15),
    ("male", "surprise", "ref_surprise_male.wav", 1.00),
    ("male", "confidence", "ref_confidence_male.wav", 1.00),
    ("male", "urgent_aggressive", "ref_urgent_aggressive_male.wav", 0.90),
    ("female", "anger", "ref_anger_female.wav", 0.92),
    ("female", "happiness", "ref_happiness_female.wav", 0.95),
    ("female", "fear", "ref_fear_female.wav", 1.00),
    ("female", "sadness", "ref_sadness_female.wav", 1.15),
]
DIFFUSION_STEPS = 16
INTELL_CFG = 0.7
SIM_CFG = 0.7


def median_f0(x, sr):
    import numpy as np
    if len(x) < int(sr * 0.05):
        return None
    frame, hop, out = int(sr * 0.04), int(sr * 0.01), []
    for s in range(0, len(x) - frame, hop):
        seg = x[s:s + frame]
        if np.sqrt(np.mean(seg ** 2)) < 0.02:
            continue
        seg = seg - seg.mean()
        ac = np.correlate(seg, seg, "full")[len(seg) - 1:]
        lo, hi = int(sr / 400), int(sr / 60)
        if hi >= len(ac):
            continue
        pk = lo + int(np.argmax(ac[lo:hi]))
        if ac[0] > 0 and ac[pk] / ac[0] > 0.45:
            out.append(sr / pk)
    return round(float(np.median(out)), 1) if out else None


def stats(path):
    import soundfile as sf
    import numpy as np
    info = sf.info(path)
    x, sr = sf.read(path)
    if x.ndim > 1:
        x = x[:, 0]
    rms = float((x ** 2).mean() ** 0.5) if len(x) else 0.0
    return {"duration_s": round(info.frames / info.samplerate, 2), "sample_rate": info.samplerate,
            "channels": info.channels, "rms": round(rms, 4),
            "peak": round(float(np.max(np.abs(x))), 3) if len(x) else 0.0,
            "f0_median_hz": median_f0(x.astype("float32"), sr),
            "valid": info.frames > 0 and rms > 0.001}


def load_wrapper(seedvc_dir, boot_path=None):
    import torch
    import yaml

    def log(msg):
        print(msg, flush=True)
        if boot_path:
            try:
                with open(boot_path, "a", encoding="utf-8") as bf:
                    bf.write(msg + "\n")
            except Exception:
                pass

    sys.path.insert(0, seedvc_dir)
    os.chdir(seedvc_dir)
    log("load: import hydra/omegaconf...")
    from hydra.utils import instantiate
    from omegaconf import DictConfig
    log("load: hydra ok; instantiate cfg...")
    log("load: cfg keys=" + ",".join(sorted(str(k) for k in
        (yaml.safe_load(open("configs/v2/vc_wrapper.yaml", encoding="utf-8")) or {}).keys())))
    cfg = DictConfig(yaml.safe_load(open("configs/v2/vc_wrapper.yaml", encoding="utf-8")))
    wrapper = instantiate(cfg)
    log("load: instantiate done; load_checkpoints (HF download)...")
    wrapper.load_checkpoints(ar_checkpoint_path=None, cfm_checkpoint_path=None)
    log("load: checkpoints done; to(cpu)...")
    device = torch.device("cpu")
    wrapper.to(device)
    wrapper.eval()
    log("load: setup_ar_caches fp16...")
    wrapper.setup_ar_caches(max_batch_size=1, max_seq_len=4096,
                            dtype=torch.float16, device=device)
    log("load: wrapper ready")
    return wrapper, device


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seedvc-dir", required=True)
    ap.add_argument("--stage1-dir", required=True)
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args()
    # absolute paths everywhere: load_wrapper chdirs into the Seed-VC repo,
    # so any relative path would silently point at the wrong directory
    args.seedvc_dir = os.path.abspath(args.seedvc_dir)
    args.stage1_dir = os.path.abspath(args.stage1_dir)
    args.out_dir = os.path.abspath(args.out_dir)

    os.makedirs(args.out_dir, exist_ok=True)
    mpath = os.path.join(args.out_dir, "stage2_manifest.json")
    boot_path = os.path.join(args.out_dir, "stage2_bootstrap.log")
    def blog(msg):
        try:
            with open(boot_path, "a", encoding="utf-8") as bf:
                bf.write(msg + "\n")
                bf.flush()
                os.fsync(bf.fileno())
        except Exception:
            pass
        print(msg, flush=True)

    with open(boot_path, "w", encoding="utf-8") as bf:
        bf.write(f"stage2 start seedvc_dir={args.seedvc_dir} stage1={args.stage1_dir}\n")
        bf.write(f"seedvc exists={os.path.exists(args.seedvc_dir)} "
                 f"inference_v2={os.path.exists(os.path.join(args.seedvc_dir, 'inference_v2.py'))}\n")
    try:
        import faulthandler
        fh = open(boot_path, "a", buffering=1)
        faulthandler.enable(file=fh)
    except Exception:
        pass

    def rss():
        try:
            for line in open("/proc/self/status", encoding="utf-8"):
                if line.startswith("VmRSS:"):
                    return line.strip()
        except Exception:
            pass
        return "VmRSS: ?"

    try:
        blog(f"import torch... {rss()}")
        import torch
        blog(f"torch {torch.__version__} ok {rss()}")
        import soundfile as sf
        blog(f"soundfile ok {rss()}")
        import numpy as np
        blog(f"numpy ok {rss()}")
    except Exception as e:
        import traceback
        with open(boot_path, "a", encoding="utf-8") as bf:
            bf.write(traceback.format_exc())
        json.dump({"fatal_error": f"imports: {e!r}"}, open(mpath, "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
        print("FATAL imports:", e, flush=True)
        return 1
    manifest = []

    def dump():
        json.dump({"conversions": manifest,
                   "settings": {"model": "Seed-VC v2 (Plachtaa/seed-vc, in-process API)",
                                "diffusion_steps": DIFFUSION_STEPS,
                                "intelligibility_cfg_rate": INTELL_CFG,
                                "similarity_cfg_rate": SIM_CFG, "convert_style": True,
                                "dtype": "float16 (CPU, as upstream inference_v2)"}},
                  open(mpath, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    t0 = time.time()
    try:
        wrapper, device = load_wrapper(os.path.abspath(args.seedvc_dir), boot_path)
    except Exception as e:
        import traceback
        traceback.print_exc()
        with open(boot_path, "a", encoding="utf-8") as bf:
            bf.write(traceback.format_exc())
        json.dump({"fatal_error": repr(e)}, open(mpath, "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
        print("FATAL wrapper load:", e, flush=True)
        return 1
    print(f"Seed-VC wrapper loaded in {round(time.time()-t0,1)}s sr={wrapper.sr}", flush=True)

    for gender, emotion, ref_fn, ladj in CONVERSIONS:
        src = os.path.abspath(os.path.join(args.stage1_dir, f"source_neutral_{gender}.wav"))
        ref = os.path.abspath(os.path.join(args.stage1_dir, ref_fn))
        if not os.path.exists(ref) and os.path.exists(ref[:-4] + "_t10.wav"):
            ref = ref[:-4] + "_t10.wav"
        out_name = f"{gender}_{emotion}.wav"
        out_wav = os.path.join(args.out_dir, out_name)
        if os.path.exists(out_wav) and os.path.getsize(out_wav) > 8000:
            manifest.append({"file": out_name, "gender": gender, "emotion": emotion,
                             "skipped_existing": True})
            dump()
            print("SKIP existing " + out_name, flush=True)
            continue
        entry = {"file": out_name, "gender": gender, "emotion": emotion,
                 "source_file": os.path.basename(src), "style_ref_file": os.path.basename(ref),
                 "length_adjust": ladj}
        t1 = time.time()
        try:
            gen = wrapper.convert_voice_with_streaming(
                source_audio_path=src,
                target_audio_path=ref,
                diffusion_steps=DIFFUSION_STEPS,
                length_adjust=ladj,
                intelligebility_cfg_rate=INTELL_CFG,
                similarity_cfg_rate=SIM_CFG,
                top_p=0.9, temperature=1.0, repetition_penalty=1.0,
                convert_style=True, anonymization_only=False,
                device=device, dtype=torch.float16, stream_output=True)
            full = None
            for _mp3, full_audio in gen:
                full = full_audio
            entry["gen_seconds"] = round(time.time() - t1, 1)
            if full is None:
                entry["error"] = "no audio yielded by wrapper"
                entry["valid"] = False
            else:
                sr, arr = full
                x = np.asarray(arr, dtype="float32").squeeze()
                peak = float(np.max(np.abs(x))) if len(x) else 0.0
                if peak > 0.89:
                    x = x * (0.89 / peak)
                sf.write(out_wav, x, int(sr), subtype="PCM_16")
                entry.update(stats(out_wav))
        except Exception as e:
            import traceback
            traceback.print_exc()
            entry["error"] = repr(e)
            entry["valid"] = False
            entry["gen_seconds"] = round(time.time() - t1, 1)
        manifest.append(entry)
        print(f"{gender}/{emotion}: valid={entry.get('valid')} dur={entry.get('duration_s')} "
              f"gen={entry.get('gen_seconds')}s {str(entry.get('error',''))[:150]}", flush=True)
        dump()

    ok = sum(1 for e in manifest if e.get("valid"))
    print(f"stage2 done: {ok}/{len(manifest)} valid")
    return 0 if ok >= 1 else 1


if __name__ == "__main__":
    sys.exit(main())
