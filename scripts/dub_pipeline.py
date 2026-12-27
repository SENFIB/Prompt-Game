"""Persian dub pipeline for HP2010 (bnd2 v3) prefetched Wave resources.
- prep: trim head/tail silence, compress internal pauses (>180ms -> 180ms)
- encode: EALayer3 v1 SPS via BNDLExplorer's eal3 (mono 48 kHz, same as originals)
- wave chunk (HP2010 layout, reverse-engineered from the provided bundles):
    0x00 u32 stream offset = 128
    0x10 u32 path offset = align4(128 + prefetch_bytes)
    0x20 f32 volume = 1.0
    0x24 f32 duration_ms
    0x28 u32 prefetch_bytes (bytes of the SPS stream stored in the bundle)
    0x30 u32 type = 2 (prefetched: remainder in EN_US\\PB\\<id>.SPS)
    0x34 u32 channels = 1
  then: prefetch SPS bytes | zero pad to 0x10 | "EN_US\\PB\\<id>.SPS\\0" | zero pad to 16
  The bundle stores H block + first D blocks; the PB file stores the remaining
  D blocks + E block (verified block-aligned splits in the original files).
"""
import sys, os, struct, wave
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'work', 'BNDLExplorer'))
sys.path.insert(0, os.path.dirname(__file__))
from bndlx import eal3

def load_wav(path):
    w = wave.open(path); sr = w.getframerate()
    x = np.frombuffer(w.readframes(w.getnframes()), dtype='<i2').copy()
    w.close()
    return x, sr

def prep_speech(x, sr, thr=0.02, max_pause=0.18, head=0.07, tail=0.15):
    """Trim silence and cap long internal pauses. x: int16 mono."""
    fr = int(sr * 0.01)
    n = len(x) // fr
    rms = np.array([np.sqrt(np.mean((x[i*fr:(i+1)*fr].astype(np.float64)/32768.0)**2)) for i in range(n)])
    voiced = rms > thr
    idx = np.where(voiced)[0]
    if len(idx) == 0: return x
    first, last = idx[0], idx[-1]
    # segments of consecutive voiced frames
    segs = []; s = first
    for i in range(first + 1, last + 2):
        if i > last or not voiced[i]:
            segs.append((s * fr, min(len(x), (i) * fr))); s = i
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

def to48k(x16, sr):
    if sr == 48000: return x16
    from scipy.signal import resample_poly
    from math import gcd
    g = gcd(48000, sr)
    y = resample_poly(x16.astype(np.float64), 48000 // g, sr // g)
    return np.clip(np.rint(y), -32768, 32767).astype(np.int16)

def encode_prepped(prepped16, sr):
    a48 = to48k(prepped16, sr)
    sps, head = eal3.encode_sps(a48[:, None], 48000)
    return sps, head, a48

def verify_roundtrip(sps, ref48):
    audio, rate, head = eal3.decode_sps(sps)
    dec = audio[:, 0].astype(np.float64)
    ref = ref48.astype(np.float64)
    n = min(len(dec), len(ref))
    if n == 0: return dict(ok=False, reason='empty decode')
    corr = float(np.corrcoef(dec[:n], ref[:n])[0, 1]) if np.std(dec[:n]) > 0 else 0.0
    return dict(ok=bool(abs(len(dec) - head['samples']) <= 576 and corr > 0.85),
                decoded_samples=int(len(dec)), header_samples=int(head['samples']),
                duration_s=head['samples'] / rate, corr=round(corr, 4))

def split_blocks(data):
    out = []; pos = 0
    while pos + 4 <= len(data):
        sz = int.from_bytes(data[pos+1:pos+4], 'big')
        out.append((pos, chr(data[pos]), sz)); pos += sz
    assert pos == len(data), f'block parse ended {pos} != {len(data)}'
    return out

def split_prefetch(sps, n_d_blocks=5):
    """Prefetch = H block + first n D blocks (as in the original resources)."""
    blocks = split_blocks(sps)
    cut = 0; d = 0
    for pos, bid, sz in blocks:
        if bid == 'D':
            d += 1
            if d == n_d_blocks: cut = pos + sz; break
        elif bid == 'H':
            continue
    if cut == 0:  # short clip: keep everything except the final E block in PB
        cut = blocks[-2][0] + blocks[-2][2] if len(blocks) > 1 else len(sps)
    return sps[:cut], sps[cut:]

def build_wave_chunk(old_chunk, wave_id, sps, samples48):
    prefetch, rest = split_prefetch(sps, 5)
    hdr = bytearray(old_chunk[:128])
    if len(hdr) < 128: hdr += b'\0' * (128 - len(hdr))
    path_off = (128 + len(prefetch) + 3) & ~3
    struct.pack_into('<I', hdr, 0x00, 128)
    struct.pack_into('<I', hdr, 0x10, path_off)
    struct.pack_into('<f', hdr, 0x20, 1.0)
    struct.pack_into('<f', hdr, 0x24, samples48 * 1000.0 / 48000.0)
    struct.pack_into('<I', hdr, 0x28, len(prefetch))
    struct.pack_into('<I', hdr, 0x30, 2)
    struct.pack_into('<I', hdr, 0x34, 1)
    path = f"EN_US\\PB\\{wave_id}.SPS\0".encode('ascii')
    chunk = bytes(hdr) + prefetch
    chunk += b'\0' * (path_off - len(chunk))
    chunk += path
    chunk += b'\0' * ((-len(chunk)) % 16)
    return chunk, rest

def dub_file(wav_path, old_chunk, wave_id, target_s=None):
    """Returns (new_wave_chunk, pb_bytes, info dict)."""
    x, sr = load_wav(wav_path)
    prepped, fitinfo = fit_tempo(x, sr, target_s)
    sps, head, a48 = encode_prepped(prepped, sr)
    ver = verify_roundtrip(sps, a48)
    chunk, rest = build_wave_chunk(old_chunk, wave_id, sps, head['samples'])
    info = dict(wav=wav_path, in_samples=len(x), in_rate=sr, fit=fitinfo,
                prepped_s=round(len(prepped)/sr, 3), sps_bytes=len(sps),
                duration_s=round(head['samples']/48000.0, 3), verify=ver)
    return chunk, rest, info

def prep_speech_v2(x, sr, thr=0.03, max_pause=0.15, head=0.06, tail=0.12, merge_gap=0.06, shoulder=0.03):
    """Silence-aware prep: drop long silences (model pauses), keep speech verbatim."""
    fr = int(sr * 0.01)
    n = len(x) // fr
    rms = np.sqrt(np.mean((x[:n*fr].reshape(n, fr).astype(np.float64)/32768.0)**2, axis=1))
    voiced = rms > thr
    # closing: fill dropouts shorter than merge_gap frames
    mg = int(merge_gap / 0.01)
    v = voiced.copy()
    i = 0
    while i < n:
        if not v[i]:
            j = i
            while j < n and not v[j]: j += 1
            if j - i <= mg and i > 0 and j < n: v[i:j] = True
            i = j
        else: i += 1
    idx = np.where(v)[0]
    if len(idx) == 0: return x
    first, last = idx[0], idx[-1]
    segs = []; s = first
    for i in range(first + 1, last + 2):
        if i > last or not v[i]:
            segs.append([s * fr, i * fr]); s = i
    sh = int(sr * shoulder)
    fade = min(int(sr * 0.003), 256)
    out = [np.zeros(int(sr * head), dtype=np.int16)]
    prev_end = None
    for ai, (a, b) in enumerate(segs):
        a2 = max(0, a - sh) if ai > 0 else a
        b2 = min(len(x), b + sh) if ai < len(segs) - 1 else b
        if prev_end is not None:
            a2 = max(a2, prev_end)
            gap = a2 - prev_end
            out.append(np.zeros(min(gap, int(sr * max_pause)), dtype=np.int16))
        seg = x[a2:b2].astype(np.float64)
        if fade > 0 and len(seg) > 2 * fade:
            seg[:fade] *= np.linspace(0, 1, fade); seg[-fade:] *= np.linspace(1, 0, fade)
        out.append(np.clip(np.rint(seg), -32768, 32767).astype(np.int16))
        prev_end = b2
    out.append(np.zeros(int(sr * tail), dtype=np.int16))
    return np.concatenate(out)

def wsola(x, tempo, W=1024, Hs=256, tol=320):
    """Pitch-preserving time-scale (tempo>1 = faster) via WSOLA. x float64 mono."""
    if tempo <= 1.0: return x.copy()
    x = x.astype(np.float64)
    win = np.hanning(W)
    overlap = W - Hs
    Ha = Hs * tempo
    y_len = int(len(x) / tempo) + W
    y = np.zeros(y_len); wsum = np.zeros(y_len)
    # first frame
    m = min(W, len(x))
    y[:m] += x[:m] * win[:m]; wsum[:m] += win[:m]
    prev_start = 0; in_pos = Ha; out_pos = Hs
    from numpy.lib.stride_tricks import sliding_window_view
    while out_pos + W <= y_len and in_pos + tol + W < len(x):
        expected = int(round(in_pos))
        ref_start = prev_start + Hs
        ref = x[ref_start:ref_start + overlap]
        if len(ref) < overlap: break
        start = max(0, expected - tol)
        seg = x[start: expected + tol + overlap]
        if len(seg) < overlap: break
        cands = sliding_window_view(seg, overlap)  # (n_candidates, overlap)
        # normalized correlation with ref
        c = cands - cands.mean(axis=1, keepdims=True)
        r = ref - ref.mean()
        denom = (np.sqrt(np.sum(c * c, axis=1)) * (np.sqrt(np.sum(r * r)) + 1e-12)) + 1e-12
        scores = (c @ r) / denom
        best = start + int(np.argmax(scores))
        y[out_pos:out_pos+W] += x[best:best+W] * win
        wsum[out_pos:out_pos+W] += win
        prev_start = best; in_pos += Ha; out_pos += Hs
    nz = wsum > 1e-6
    y[nz] /= wsum[nz]
    return y[:int(len(x) / tempo)]

def fit_tempo(x16, sr, target_s, max_tempo=1.45):
    """Prep (pause compression) then WSOLA so duration <= target if possible."""
    y = prep_speech_v2(x16, sr)
    dur = len(y) / sr
    info = dict(prepped_s=round(dur, 3), tempo=1.0)
    if target_s and dur > target_s:
        tempo = min(max_tempo, dur / target_s)
        if tempo > 1.02:
            yf = wsola(y.astype(np.float64), tempo)
            cand = np.clip(np.rint(yf), -32768, 32767).astype(np.int16)
            # safety: never accept a (near-)silent stretch result
            rms = lambda a: float(np.sqrt(np.mean((a.astype(np.float64)/32768.0)**2))) if len(a) else 0.0
            if len(cand) and rms(cand) > 0.4 * rms(y):
                y = cand
            else:
                info['tempo_fallback'] = 'wsola rejected (silent), kept natural pace'
            info['tempo'] = round(float(tempo), 3)
            info['fitted_s'] = round(len(y) / sr, 3)
    return y, info
