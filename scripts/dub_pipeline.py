#!/usr/bin/env python3
"""Dub pipeline (mirrors the proven NFS-project architecture):

  text (normal Persian orthography)
    -> pronunciation_dict.json layer (TTS-input only, display text untouched)
    -> Microsoft Edge TTS (edge-tts, free, no key)
         MAIN = fa-IR-FaridNeural (male, fixed)
         CO   = fa-IR-DavoodNeural if available else Farid pitch/rate-shifted
         FEM  = fa-IR-DilaraNeural (real female voice, fixed)
       prosody control is ONLY rate/pitch/volume (per-emotion table below) —
       Edge voices have no native emotion acting; ceiling is transparent.
    -> prep_speech: trim head/tail silence, cap internal pauses to <=180ms,
       short 5ms fades (tight radio lines that fit game timing)
    -> resample to 48000 Hz (pre-encode stage; EALayer3/EAOpus packing later)

Emotion -> prosody (rate %, pitch Hz, volume %):
  neutral          +0%   +0Hz   +0%
  goal/excitement  +15%  +4Hz  +30%
  anger            +10%  +2Hz  +30%
  fear             +20%  +6Hz  +10%
  anxiety_panic    +25%  +8Hz  +10%
  sadness          -15%  -3Hz  -15%
  surprise         +5%   +6Hz  +10%
  confidence       +0%   -1Hz  +10%
  urgent_aggressive+20%  +0Hz  +40%
"""
import asyncio, json, math, re, subprocess, tempfile, time
from pathlib import Path

import numpy as np

ROOT = Path.cwd().resolve()
HERE = Path(__file__).resolve().parent
NATIVE_SR = 24000
OUT_SR = 48000

EMOTION_PROSODY = {
    "neutral":           ("+0%",  "+0Hz", "+0%"),
    "goal_excitement":   ("+15%", "+4Hz", "+30%"),
    "excitement":        ("+15%", "+5Hz", "+25%"),
    "anger":             ("+10%", "+2Hz", "+30%"),
    "fear":              ("+20%", "+6Hz", "+10%"),
    "anxiety_panic":     ("+25%", "+8Hz", "+10%"),
    "sadness":           ("-15%", "-3Hz", "-15%"),
    "surprise":          ("+5%",  "+6Hz", "+10%"),
    "confidence":        ("+0%",  "-1Hz", "+10%"),
    "urgent_aggressive": ("+20%", "+0Hz", "+40%"),
}


def log(*a):
    print("[dub]", *a, flush=True)


def load_pronunciation_dict(path=None):
    p = Path(path) if path else HERE / "pronunciation_dict.json"
    if p.exists():
        return json.loads(p.read_text(encoding="utf-8"))
    return {}


def apply_pronunciation(text, pron_dict):
    """Replace whole-word tokens for TTS input only (display text unchanged)."""
    if not pron_dict:
        return text
    out = text
    for key in sorted(pron_dict, key=len, reverse=True):
        out = re.sub(r"(?<!\w)" + re.escape(key) + r"(?!\w)", pron_dict[key], out)
    return out


# --------------------------------------------------------------------------
# prep_speech: trim silence, cap pauses (<=180ms), short fades
# --------------------------------------------------------------------------
def _frame_rms(y, frame):
    n = len(y) // frame
    if n == 0:
        return np.zeros(0, dtype=np.float64)
    fr = np.asarray(y[: n * frame], dtype=np.float64).reshape(n, frame)
    return np.sqrt(np.mean(fr ** 2, axis=1))


def prep_speech(y, sr, max_pause_ms=180, fade_ms=5, thresh_db=-50.0, pad_ms=20):
    y = np.asarray(y, dtype=np.float32).reshape(-1)
    info = {"orig_s": round(len(y) / sr, 3) if sr else 0}
    if len(y) == 0 or sr == 0:
        return y, {**info, "note": "empty"}
    frame = max(1, int(round(sr * 0.010)))          # 10 ms frames
    thr = 10 ** (thresh_db / 20.0)
    rms = _frame_rms(y, frame)
    active = np.where(rms >= thr)[0]
    if len(active) == 0:
        return y, {**info, "note": "all silent"}
    pad = int(pad_ms / 1000.0 * sr)
    start = max(0, int(active[0]) * frame - pad)
    end = min(len(y), int(active[-1] + 1) * frame + pad)
    y2 = y[start:end]
    # pad to whole frames for pause processing
    rem = len(y2) % frame
    if rem:
        y2 = np.concatenate([y2, np.zeros(frame - rem, dtype=np.float32)])
    rms2 = _frame_rms(y2, frame)
    silent = rms2 < thr
    max_silent_frames = max(1, int(round(max_pause_ms / 10.0)))
    keep = []
    i, n = 0, len(silent)
    capped = 0
    while i < n:
        if not silent[i]:
            keep.append(i)
            i += 1
        else:
            j = i
            while j < n and silent[j]:
                j += 1
            run = j - i
            # internal run only (not leading/trailing remnants)
            if i > 0 and j < n and run > max_silent_frames:
                keep.extend(range(i, i + max_silent_frames))
                capped += 1
            else:
                keep.extend(range(i, j))
            i = j
    if keep:
        idx = np.concatenate([np.arange(k * frame, (k + 1) * frame) for k in keep])
        y2 = y2[idx]
    # short fades
    fl = int(sr * fade_ms / 1000.0)
    if fl > 1 and len(y2) > 2 * fl:
        ramp = np.linspace(0.0, 1.0, fl, dtype=np.float32)
        y2 = y2.copy()
        y2[:fl] *= ramp
        y2[-fl:] *= ramp[::-1]
    info.update({"trimmed_start_s": round(start / sr, 3),
                 "pauses_capped": capped,
                 "proc_s": round(len(y2) / sr, 3)})
    return y2.astype(np.float32), info


def resample_to(y, sr_from, sr_to=OUT_SR):
    y = np.asarray(y, dtype=np.float32).reshape(-1)
    if sr_from == sr_to or len(y) == 0:
        return y
    from scipy.signal import resample_poly
    g = math.gcd(int(sr_from), int(sr_to))
    return resample_poly(y, sr_to // g, sr_from // g).astype(np.float32)


# --------------------------------------------------------------------------
# Edge TTS synthesis (network: speech.platform.bing.com)
# --------------------------------------------------------------------------
async def _edge_save(text, voice, rate, pitch, volume, out_mp3, retries=4):
    import edge_tts
    last = None
    for attempt in range(1, retries + 1):
        try:
            c = edge_tts.Communicate(text, voice=voice, rate=rate, pitch=pitch, volume=volume)
            await c.save(str(out_mp3))
            if Path(out_mp3).stat().st_size > 1024:
                return
            last = RuntimeError("empty mp3 returned")
        except Exception as e:
            last = e
        log(f"edge attempt {attempt} failed ({type(last).__name__}: {str(last)[:120]}); retrying...")
        await asyncio.sleep(2 * attempt)
    raise RuntimeError(f"edge-tts failed after {retries} tries: {type(last).__name__}: {str(last)[:200]}")


def decode_mp3(mp3_path, sr=NATIVE_SR):
    import soundfile as sf
    try:
        import miniaudio
        d = miniaudio.decode_file(str(mp3_path), output_format=miniaudio.SampleFormat.SIGNED16,
                                  nchannels=1, sample_rate=sr)
        y = np.asarray(d.samples, dtype=np.int16).astype(np.float32) / 32768.0
        return y.reshape(-1), int(sr)
    except Exception as e1:
        log("miniaudio decode failed, falling back to ffmpeg:", type(e1).__name__, str(e1)[:120])
    with tempfile.TemporaryDirectory() as td:
        wav_path = Path(td) / "decoded.wav"
        r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(mp3_path),
                            "-ar", str(sr), "-ac", "1", str(wav_path)],
                           capture_output=True, text=True, timeout=300)
        if r.returncode != 0:
            raise RuntimeError(f"ffmpeg decode failed: {r.stderr[:300]}")
        y, got_sr = sf.read(str(wav_path), dtype="float32", always_2d=False)
        if getattr(y, "ndim", 1) > 1:
            y = y.mean(axis=1)
        return np.asarray(y, dtype=np.float32).reshape(-1), int(got_sr)


def synthesize_line(display_text, voice, emotion="neutral", pron_dict=None,
                    rate=None, pitch=None, volume=None, out_sr=OUT_SR):
    """Full per-line path. Returns (samples@out_sr float32, info dict)."""
    er, ep, ev = EMOTION_PROSODY.get(emotion, EMOTION_PROSODY["neutral"])
    rate = rate or er
    pitch = pitch or ep
    volume = volume or ev
    tts_text = apply_pronunciation(display_text, pron_dict or {})
    t0 = time.time()
    with tempfile.TemporaryDirectory() as td:
        mp3 = Path(td) / "line.mp3"
        log(f"edge synth voice={voice} rate={rate} pitch={pitch} vol={volume} :: {tts_text[:60]}")
        asyncio.run(_edge_save(tts_text, voice, rate, pitch, volume, mp3))
        y, sr = decode_mp3(mp3, NATIVE_SR)
    y_prep, prep_info = prep_speech(y, sr)
    y_out = resample_to(y_prep, sr, out_sr)
    peak = float(np.max(np.abs(y_out))) if len(y_out) else 0.0
    if peak > 1e-6:
        y_out = y_out * (0.95 / peak)
    info = {"voice": voice, "emotion": emotion, "rate": rate, "pitch": pitch, "volume": volume,
            "display_text": display_text, "tts_text": tts_text,
            "gen_seconds": round(time.time() - t0, 2), **prep_info}
    return y_out.astype(np.float32), info


def list_fa_voices():
    import edge_tts
    voices = asyncio.run(edge_tts.list_voices())
    fa = [v for v in voices if str(v.get("ShortName", "")).startswith("fa-IR")]
    for v in fa:
        log("FA VOICE:", v.get("ShortName"), "| Gender:", v.get("Gender"), "| Locale:", v.get("Locale"))
    return fa


def write_wav(path, y, sr):
    import wave as wavlib
    y = np.clip(np.asarray(y, dtype=np.float32).reshape(-1), -1.0, 1.0)
    pcm = (y * 32767).astype(np.int16)
    with wavlib.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(int(sr))
        w.writeframes(pcm.tobytes())
