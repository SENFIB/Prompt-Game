#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
generate_ingame_emotion_test.py — احساس روی صدای داخل بازی، بدون عوض‌کردن صدا.

ورودی صدا: ضبط‌های دیسپچر داخل بازی (fa-IR-DilaraNeural) در samples/ingame_dilara/
دو مسیر تست (کاربر انتخاب می‌کند):
  A) OmniVoice clone از رفرنس داخل بازی + دستور احساس/سرعت/بازی روی متن
  B) همان موتور Edge (دیلارا) با بازی تکه‌تکه: rate/pitch متفاوت هر بخش + مکث
کلمات و ترتیب جمله‌ها در همه نسخه‌ها دقیقاً یکسان می‌مانند؛ فقط جمله‌بندی/مکث/سرعت/دستور احساس فرق می‌کند.
خروجی: work/output/tests/ingame_emotion/
"""
import asyncio
import inspect
import json
import os
import subprocess
import sys
import time
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
OUT = "work/output/tests/ingame_emotion"
REF_WAV = "samples/ingame_dilara/r6_644491.wav"
REF_NEAR = "samples/ingame_dilara/r5_644563.wav"

PURSUIT = "مرکز! مظنون از جاده منحرف شده و داره بدون کنترل رانندگی می‌کنه. درخواست نیروی کمکی برای تعقیب دارم!"
PURSUIT_ANXIOUS = "مرکز! مظنون از جاده منحرف شده… و داره بدون کنترل رانندگی می‌کنه… درخواست نیروی کمکی برای تعقیب دارم!"
PULLOVER = "راننده، بزن کنار و ماشین رو متوقف کن! تکرار می‌کنم، بزن کنار و متوقف شو!"
REF_TEXT = "مظنون از جاده خارج شد! تکرار می‌کنم، از جاده خارج شده و وارد مسیر خارج از جاده شده! درخواست نیروی کمکی فوری دارم!"

# (file_suffix, line_id, text, speed, instruct_or_None, tag_prefix)
OMNI_LINES = [
    ("pursuit_neutral_clone", "644543", PURSUIT, 1.0, None, ""),
    ("pursuit_urgent_clone", "644543", PURSUIT, 1.18, "urgent, aggressive, shouting, tense, fast-paced, police radio", ""),
    ("pursuit_anxious_clone", "644543", PURSUIT_ANXIOUS, 1.12, "anxious, panicked, nervous, breathless, urgent", ""),
    ("pursuit_sad_clone", "644543", PURSUIT, 0.85, "sad, emotional, heavy, slow, affected", "[sigh] "),
    ("pullover_neutral_clone", "527103", PULLOVER, 1.0, None, ""),
    ("pullover_angry_clone", "527103", PULLOVER, 1.08, "angry, authoritative, commanding, shouting an order", ""),
]

# Edge: همان صدای دیلارا؛ هر خط به بخش‌ها شکسته می‌شود و هر بخش rate/pitch جدا می‌گیرد (بازی ریتم/تأکید/مکث)
EDGE_LINES = [
    ("pursuit_urgent_edge", [
        ("مرکز!", "+15%", "+8Hz", 0.0),
        ("مظنون از جاده منحرف شده و داره بدون کنترل رانندگی می‌کنه.", "+30%", "+12Hz", 0.12),
        ("درخواست نیروی کمکی برای تعقیب دارم!", "+25%", "+10Hz", 0.15),
    ]),
    ("pursuit_anxious_edge", [
        ("مرکز!", "+30%", "+15Hz", 0.0),
        ("مظنون از جاده منحرف شده و داره بدون کنترل رانندگی می‌کنه.", "+40%", "+18Hz", 0.06),
        ("درخواست نیروی کمکی برای تعقیب دارم!", "+35%", "+15Hz", 0.08),
    ]),
    ("pullover_angry_edge", [
        ("راننده، بزن کنار و ماشین رو متوقف کن!", "+10%", "+5Hz", 0.0),
        ("تکرار می‌کنم، بزن کنار و متوقف شو!", "+25%", "+15Hz", 0.25),
    ]),
    # v2 تاییدشده کاربر: همان صدای دیلارا، حس فقط یکمی بیشتر از اصل + اعراب کامل فقط در لایه تلفظ
    # (متن نمایشی/زیرنویس املای نرمال می‌ماند؛ اعراب اینجا فقط ورودی موتور گفتار است)
    ("pursuit_locked_v2", [
        ("مَرْکَز!", "+8%", "+5Hz", 0.0),
        ("مَظْنون اَز جادِّه مُنْحَرِف شُدِه، وَ دارِه بِدونِ کُنتُرُل رانَندِگی می‌کُنِه.", "+15%", "+8Hz", 0.12),
        ("دَرخواستِ نیرویِ کَمَکی بَرایِ تَعقیب دارَم!", "+12%", "+7Hz", 0.12),
    ]),
    # v3: هر خط یک‌جا (بدون چسباندن تکه‌ها) تا روانی ۸ ثانیه اول حفظ شود؛ بدون اعراب، حس ملایم
    ("pursuit_urgent_v3", [
        (PURSUIT, "+18%", "+7Hz", 0.0),
    ]),
    ("pursuit_anxious_v3", [
        (PURSUIT_ANXIOUS, "+22%", "+10Hz", 0.0),
    ]),
    ("pullover_angry_v3", [
        (PULLOVER, "+10%", "+5Hz", 0.0),
    ]),
]

# v4 (تأیید کاربر روی اولی): کمترین تغییر نسبت به اصل — تلفظ دقیق‌تر فقط با دیکشنری تلفظ پروژه
# (چند کلمه کلیدی اعراب می‌گیرند، نه کل جمله) + حس فقط یکمی بیشتر. زن/مرد طبق نقش خط در dub_script.
EDGE_LINES_V4 = [
    ("pursuit_v4", "fa-IR-DilaraNeural", [
        (PURSUIT, "+6%", "+3Hz", 0.0),
    ]),
    ("male_epic_urgent_v4", "fa-IR-FaridNeural", [
        ("در تعقیب یه لامبورگینی زرد!", "+12%", "+4Hz", 0.0),
    ]),
    ("female_welcome_v4", "fa-IR-DilaraNeural", [
        ("خوش اومدی کارآموز!", "+6%", "+3Hz", 0.0),
    ]),
]

manifest = []


def valid_wav(path):
    try:
        w = wave.open(path, "rb")
        ok = w.getnframes() > 2400 and w.getframerate() in (22050, 24000, 44100, 48000)
        w.close()
        return ok
    except Exception:
        return False


def dump():
    json.dump({"lines": manifest, "reference_wav": REF_WAV, "reference_text": REF_TEXT},
              open(os.path.join(OUT, "ingame_emotion_manifest.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)


def run_omni():
    from omnivoice_engine import OmniVoiceEngine
    eng = OmniVoiceEngine()
    model = eng.load()
    params = {}
    try:
        params = inspect.signature(model.generate).parameters
    except Exception:
        pass
    has_instruct = "instruct" in params
    print(f"OmniVoice loaded; instruct supported: {has_instruct}", flush=True)
    prompt = None
    try:
        prompt = model.create_voice_clone_prompt(ref_audio=REF_WAV, ref_text=REF_TEXT)
    except Exception as e:
        print(f"clone prompt failed ({e!r}); raw ref fallback", flush=True)
    import soundfile as sf
    import numpy as np
    for suffix, line_id, text, speed, instruct, tag in OMNI_LINES:
        out = os.path.join(OUT, suffix + ".wav")
        entry = {"file": suffix + ".wav", "engine": "omnivoice-clone", "line_id": line_id,
                 "speed": speed, "instruct": instruct, "tag": tag or None}
        if valid_wav(out):
            entry["skipped_existing"] = True
            manifest.append(entry); dump(); continue
        t0 = time.time()
        full_text = (tag + text) if tag else text
        base_kwargs = dict(text=full_text, num_step=20, speed=float(speed))
        if prompt is not None:
            base_kwargs["voice_clone_prompt"] = prompt
        else:
            base_kwargs["ref_audio"] = REF_WAV
            base_kwargs["ref_text"] = REF_TEXT
        if "language_id" in params:
            base_kwargs["language_id"] = "fa"
        elif "language" in params:
            base_kwargs["language"] = "fa"
        attempts = []
        if instruct and has_instruct:
            attempts.append({**base_kwargs, "instruct": instruct})
        attempts.append(base_kwargs)
        done = False
        for att in attempts:
            try:
                att = {k: v for k, v in att.items() if k in params or k == "text"}
                audio = model.generate(**att)
                x = audio[0] if isinstance(audio, (list, tuple)) else audio
                x = np.asarray(x, dtype="float32").squeeze()
                if len(x) == 0:
                    raise RuntimeError("empty audio")
                peak = float(np.max(np.abs(x)))
                if peak > 0.89:
                    x = x * (0.89 / peak)
                sf.write(out, x, 24000, subtype="PCM_16")
                entry["instruct_used"] = bool(instruct and has_instruct and att is not attempts[-1] if len(attempts) > 1 else False)
                done = True
                break
            except Exception as e:
                entry["attempt_error"] = repr(e)[:300]
                print(f"{suffix}: attempt failed {e!r}", flush=True)
        entry["gen_seconds"] = round(time.time() - t0, 1)
        entry["valid"] = valid_wav(out)
        if not done:
            entry["error"] = entry.get("attempt_error", "failed")
        manifest.append(entry); dump()
        print(f"{suffix}: valid={entry['valid']} in {entry['gen_seconds']}s", flush=True)


def _ffmpeg():
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def _edge_one(text, voice, rate, pitch, out_mp3):
    import edge_tts

    async def _run():
        await edge_tts.Communicate(text, voice, rate=rate, pitch=pitch).save(out_mp3)
    asyncio.run(_run())


def run_edge():
    ff = _ffmpeg()
    tmp = os.path.join(OUT, "_edge_tmp")
    os.makedirs(tmp, exist_ok=True)
    for suffix, segs in EDGE_LINES:
        out = os.path.join(OUT, suffix + ".wav")
        entry = {"file": suffix + ".wav", "engine": "edge-dilara-prosody", "segments": len(segs)}
        if valid_wav(out):
            entry["skipped_existing"] = True
            manifest.append(entry); dump(); continue
        t0 = time.time()
        try:
            chunks = []
            sr = 24000
            for i, (txt, rate, pitch, gap_before) in enumerate(segs):
                mp3 = os.path.join(tmp, f"{suffix}_{i}.mp3")
                wavseg = os.path.join(tmp, f"{suffix}_{i}.wav")
                _edge_one(txt, "fa-IR-DilaraNeural", rate, pitch, mp3)
                subprocess.run([ff, "-y", "-v", "error", "-i", mp3, "-ar", "24000", "-ac", "1",
                                "-c:a", "pcm_s16le", wavseg], check=True)
                w = wave.open(wavseg, "rb")
                sr = w.getframerate()
                raw = w.readframes(w.getnframes()); w.close()
                if gap_before > 0:
                    chunks.append(b"\x00\x00" * int(sr * gap_before))
                chunks.append(raw)
            w = wave.open(out, "wb")
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
            for c in chunks:
                w.writeframes(c)
            w.close()
            entry["valid"] = valid_wav(out)
        except Exception as e:
            import traceback
            traceback.print_exc()
            entry["error"] = repr(e)[:400]
            entry["valid"] = False
        entry["gen_seconds"] = round(time.time() - t0, 1)
        manifest.append(entry); dump()
        print(f"{suffix}: valid={entry.get('valid')} in {entry['gen_seconds']}s err={entry.get('error','')}", flush=True)


def run_edge_v4():
    ff = _ffmpeg()
    tmp = os.path.join(OUT, "_edge_tmp")
    os.makedirs(tmp, exist_ok=True)
    try:
        from engines import apply_pronunciation
    except Exception:
        def apply_pronunciation(t):
            return t
    for suffix, voice, segs in EDGE_LINES_V4:
        out = os.path.join(OUT, suffix + ".wav")
        entry = {"file": suffix + ".wav", "engine": "edge-v4-wholeline", "voice": voice}
        if valid_wav(out):
            entry["skipped_existing"] = True
            manifest.append(entry); dump(); continue
        t0 = time.time()
        try:
            chunks = []
            sr = 24000
            for i, (txt, rate, pitch, gap_before) in enumerate(segs):
                mp3 = os.path.join(tmp, f"{suffix}_{i}.mp3")
                wavseg = os.path.join(tmp, f"{suffix}_{i}.wav")
                _edge_one(apply_pronunciation(txt), voice, rate, pitch, mp3)
                subprocess.run([ff, "-y", "-v", "error", "-i", mp3, "-ar", "24000", "-ac", "1",
                                "-c:a", "pcm_s16le", wavseg], check=True)
                w = wave.open(wavseg, "rb")
                sr = w.getframerate()
                raw = w.readframes(w.getnframes()); w.close()
                if gap_before > 0:
                    chunks.append(b"\x00\x00" * int(sr * gap_before))
                chunks.append(raw)
            w = wave.open(out, "wb")
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
            for c in chunks:
                w.writeframes(c)
            w.close()
            entry["valid"] = valid_wav(out)
        except Exception as e:
            import traceback
            traceback.print_exc()
            entry["error"] = repr(e)[:400]
            entry["valid"] = False
        entry["gen_seconds"] = round(time.time() - t0, 1)
        manifest.append(entry); dump()
        print(f"{suffix}: valid={entry.get('valid')} in {entry['gen_seconds']}s err={entry.get('error','')}", flush=True)


def main():
    os.makedirs(OUT, exist_ok=True)
    which = sys.argv[1] if len(sys.argv) > 1 else "both"
    if which in ("edge", "both"):
        try:
            run_edge()
            run_edge_v4()
        except Exception as e:
            print(f"EDGE TRACK FAILED: {e!r}", flush=True)
            manifest.append({"file": "_edge_track", "error": repr(e)[:400]})
            dump()
    if which in ("omni", "both"):
        run_omni()
    dump()
    ok = sum(1 for m in manifest if m.get("valid") or m.get("skipped_existing"))
    print(f"DONE valid={ok}/{len(manifest)}", flush=True)


if __name__ == "__main__":
    main()
