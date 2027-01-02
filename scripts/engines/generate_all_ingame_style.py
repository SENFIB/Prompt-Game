#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
generate_all_ingame_style.py — همه خط‌های دوبله با همان شیوه صدای اولِ تأییدشده.

شیوه (عین ضبط‌های داخل بازی): یک‌جا با Edge TTS (زن: Dilara، مرد: Farid) +
اصلاح تلفظ فقط در لایه دیکشنری جدا + برش سکوت و محدودکردن مکث‌های وسط جمله
به ۱۸۰ms (prep_speech). متن نمایشی املای نرمال می‌ماند. حس فقط یک پله ملایم
روی سرعت/زیربمی بر اساس emotion هر خط از dub_script.
خروجی: work/output/tests/all_ingame_style/<wave_id>.wav + manifest.json
"""
import asyncio
import json
import os
import subprocess
import sys
import time
import wave

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
SCRIPT = os.path.join(ROOT, "scripts", "dubbing", "dub_script.json")
PRON = os.path.join(ROOT, "scripts", "dubbing", "pronunciation_dict.json")
OUT = os.path.join(ROOT, "work", "output", "tests", "all_ingame_style")

VOICE_F = "fa-IR-DilaraNeural"
VOICE_M = "fa-IR-FaridNeural"
# حس ملایم بر اساس emotion خط (همان شیوه اولی: تغییر کم)
EMOTION_PROSODY = {
    "calm_conversation": ("+2%", "+1Hz"),
    "confidence_authority": ("+6%", "+3Hz"),
    "urgency_tension": ("+12%", "+5Hz"),
    "happiness_excitement": ("+10%", "+6Hz"),
    "surprise_shock": ("+14%", "+8Hz"),
}
CONCURRENCY = 4


def load_pron():
    try:
        d = json.load(open(PRON, encoding="utf-8"))
        return d.get("words", d) if isinstance(d, dict) else {}
    except Exception:
        return {}


PRON_DICT = load_pron()

try:
    PREV_DUR = json.load(open(os.path.join(ROOT, "scripts", "dubbing", "prev_durations.json"), encoding="utf-8"))
except Exception:
    PREV_DUR = {}
try:
    DUB_TEXTS = json.load(open(os.path.join(ROOT, "scripts", "dubbing", "dub_texts.json"), encoding="utf-8"))
except Exception:
    DUB_TEXTS = {}


def targeted_rate(line, base_rate):
    """سرعت را طوری تنظیم کن که جمله کامل در تایم‌اسلات اصلی بازی جا شود
    (جلوگیری از قطع‌شدن جمله وسط بازی)."""
    try:
        base_pct = int(str(base_rate).rstrip("%"))
    except Exception:
        base_pct = 2
    wid = str(line.get("wave_id", ""))
    prev = PREV_DUR.get(wid)
    tgt = float(line.get("target_duration_s") or 0)
    if prev and tgt > 0:
        pct = base_pct + int(round((float(prev) / tgt - 1.0) * 100))
        pct = max(-5, min(80, pct))
        return f"{pct:+d}%"
    return base_rate


def apply_pronunciation(text):
    for w in sorted(PRON_DICT, key=len, reverse=True):
        if w in text:
            text = text.replace(w, PRON_DICT[w])
    return text


def prep_speech(x, sr, thr=0.02, max_pause=0.22, head=0.07, tail=0.15):
    """عین prep_speech در dub_pipeline: برش سکوت اول/آخر + سقف مکث وسط ۱۸۰ms + فید."""
    fr = int(sr * 0.01)
    n = len(x) // fr
    if n == 0:
        return x
    rms = np.array([np.sqrt(np.mean((x[i * fr:(i + 1) * fr].astype(np.float64) / 32768.0) ** 2))
                    for i in range(n)])
    voiced = rms > thr
    idx = np.where(voiced)[0]
    if len(idx) == 0:
        return x
    first, last = idx[0], idx[-1]
    segs = []
    s = first
    for i in range(first + 1, last + 2):
        if i > last or not voiced[i]:
            segs.append((s * fr, min(len(x), i * fr)))
            s = i
    fade = min(int(sr * 0.003), 256)
    out = [np.zeros(int(sr * head), dtype=np.int16)]
    prev_end = None
    for a, b in segs:
        if prev_end is not None:
            gap = a - prev_end
            keep = min(gap, int(sr * max_pause))
            out.append(np.zeros(keep, dtype=np.int16))
        seg = x[a:b].astype(np.float64)
        if fade > 0 and len(seg) > 2 * fade:
            seg[:fade] *= np.linspace(0, 1, fade)
            seg[-fade:] *= np.linspace(1, 0, fade)
        out.append(np.clip(np.rint(seg), -32768, 32767).astype(np.int16))
        prev_end = b
    out.append(np.zeros(int(sr * tail), dtype=np.int16))
    return np.concatenate(out)


def decode_and_prep(mp3_path, wav_path):
    import imageio_ffmpeg
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    raw_wav = wav_path + ".raw.wav"
    subprocess.run([ff, "-y", "-v", "error", "-i", mp3_path, "-ar", "24000", "-ac", "1",
                    "-c:a", "pcm_s16le", raw_wav], check=True)
    w = wave.open(raw_wav, "rb")
    sr = w.getframerate()
    x = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").copy()
    w.close()
    y = prep_speech(x, sr)
    w = wave.open(wav_path, "wb")
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
    w.writeframes(y.astype("<i2").tobytes()); w.close()
    os.remove(raw_wav)
    return len(y) / sr


async def synth_one(sem, line, ff_tmp_dir, results):
    import edge_tts
    wid = str(line["wave_id"])
    gender = line.get("gender", "F")
    voice = VOICE_M if gender == "M" else VOICE_F
    rate, pitch = EMOTION_PROSODY.get(line.get("emotion", ""), ("+2%", "+1Hz"))
    rate = targeted_rate(line, rate)  # v29: fit full sentence into original slot
    _fa = DUB_TEXTS.get(wid, line.get("fa", ""))
    text = apply_pronunciation(_fa)
    out = os.path.join(OUT, wid + ".wav")
    entry = {"wave_id": wid, "gender": gender, "emotion": line.get("emotion"),
             "voice": voice, "rate": rate, "pitch": pitch}
    if os.path.exists(out) and os.path.getsize(out) > 4000:
        entry["skipped_existing"] = True
        results.append(entry)
        return
    async with sem:
        mp3 = os.path.join(ff_tmp_dir, wid + ".mp3")
        last_err = None
        for attempt in range(3):
            try:
                await edge_tts.Communicate(text, voice, rate=rate, pitch=pitch).save(mp3)
                dur = await asyncio.to_thread(decode_and_prep, mp3, out)
                entry["valid"] = os.path.exists(out) and os.path.getsize(out) > 4000
                entry["duration_s"] = round(dur, 2)
                last_err = None
                break
            except Exception as e:
                last_err = e
                await asyncio.sleep(2 * (attempt + 1))
        if last_err is not None:
            entry["valid"] = False
            entry["error"] = repr(last_err)[:300]
        results.append(entry)


async def main_async():
    lines = json.load(open(SCRIPT, encoding="utf-8"))
    if isinstance(lines, dict):
        lines = lines.get("lines", [])
    _extra_path = os.path.join(ROOT, "scripts", "dubbing", "extra_waves.json")
    if os.path.exists(_extra_path):
        _seen = {str(x.get("wave_id")) for x in lines}
        for _x in json.load(open(_extra_path, encoding="utf-8")):
            if str(_x.get("wave_id")) not in _seen:
                lines.append({**{k: _x.get(k) for k in ("wave_id", "fa", "gender", "emotion")}, "target_duration_s": _x.get("en_dur")})
    os.makedirs(OUT, exist_ok=True)
    tmp = os.path.join(OUT, "_tmp_mp3")
    os.makedirs(tmp, exist_ok=True)
    sem = asyncio.Semaphore(CONCURRENCY)
    results = []
    t0 = time.time()
    tasks = [synth_one(sem, ln, tmp, results) for ln in lines]
    done = 0
    for coro in asyncio.as_completed(tasks):
        await coro
        done += 1
        if done % 25 == 0 or done == len(tasks):
            ok = sum(1 for r in results if r.get("valid") or r.get("skipped_existing"))
            print(f"{done}/{len(tasks)} valid={ok} elapsed={round(time.time()-t0)}s", flush=True)
            json.dump({"lines": results, "total": len(lines)},
                      open(os.path.join(OUT, "manifest.json"), "w", encoding="utf-8"),
                      ensure_ascii=False, indent=1)
    ok = sum(1 for r in results if r.get("valid") or r.get("skipped_existing"))
    print(f"DONE valid={ok}/{len(lines)} in {round(time.time()-t0)}s", flush=True)


if __name__ == "__main__":
    asyncio.run(main_async())
