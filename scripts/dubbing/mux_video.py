#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
mux_video.py — میکس دوبله فارسی روی ویدیوی گیم‌پلی با ffmpeg.

ورودی ویدیو دست‌نخورده (جریان ویدیو copy می‌شود تا رزولوشن/فریم‌ریت حفظ شود).
صدای اصلی هنگام دیالوگ فارسی duck می‌شود (sidechaincompress با کلید = ترک دوبله)،
موسیقی و افکت‌های مهم باقی می‌مانند؛ دیالوگ فارسی روی آن میکس می‌شود.

timeline.json: [{"start_s": 12.5, "wav": "lines/123.wav", "gain_db": 0.0}, ...]
مسیر wav نسبت به پوشه timeline یا مطلق.

کاربرد:
  python mux_video.py --video gameplay.mp4 --timeline timeline.json --out dubbed_fa.mp4
ffmpeg از سیستم یا پکیج imageio-ffmpeg (pip) پیدا می‌شود.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys


def find_ffmpeg(explicit=None):
    if explicit and os.path.exists(explicit):
        return explicit
    w = shutil.which("ffmpeg")
    if w:
        return w
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


def build_command(ffmpeg, video, timeline_items, base_dir, out):
    inputs = ["-i", video]
    for it in timeline_items:
        p = it["wav"] if os.path.isabs(it["wav"]) else os.path.join(base_dir, it["wav"])
        inputs += ["-i", p]
    n = len(timeline_items)
    parts = []
    # ساخت ترک دوبله: هر خط با تأخیر و گین خودش
    delayed = []
    for i, it in enumerate(timeline_items):
        idx = i + 1
        delay_ms = int(round(float(it["start_s"]) * 1000))
        gain = float(it.get("gain_db", 0.0))
        parts.append(f"[{idx}:a]aresample=48000,adelay={delay_ms}|{delay_ms},volume={gain}dB[d{i}]")
        delayed.append(f"[d{i}]")
    if n == 1:
        parts.append(f"{delayed[0]}anull[dub]")
    else:
        parts.append("".join(delayed) + f"amix=inputs={n}:normalize=0:duration=longest[dub]")
    # صدای اصلی مستقیم به sidechaincompress می‌رود (خروجی بلااستفاده split خطای binding می‌دهد)
    parts.append("[0:a]aresample=48000[aorig]")
    parts.append("[aorig]anull[orig]")
    parts.append("[dub]asplit=2[dubmix][dubkey]")
    parts.append("[orig][dubkey]sidechaincompress=threshold=0.03:ratio=6:attack=25:release=300:makeup=1[ducked]")
    parts.append("[ducked][dubmix]amix=inputs=2:weights=1 1:normalize=0:duration=first,"
                 "alimiter=limit=0.95[aout]")
    filt = ";".join(parts)
    return [ffmpeg, "-y"] + inputs + [
        "-filter_complex", filt,
        "-map", "0:v:0", "-map", "[aout]",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
        "-movflags", "+faststart", out,
    ]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--timeline", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--ffmpeg", default=None)
    args = ap.parse_args()

    ffmpeg = find_ffmpeg(args.ffmpeg)
    if not ffmpeg:
        print("ffmpeg یافت نشد (sudo apt install ffmpeg یا pip install imageio-ffmpeg)", file=sys.stderr)
        return 2
    timeline = json.load(open(args.timeline, encoding="utf-8"))
    base_dir = os.path.dirname(os.path.abspath(args.timeline))
    cmd = build_command(ffmpeg, args.video, timeline, base_dir, args.out)
    print("RUN:", " ".join(cmd[:2]), "... (filter_complex با", len(timeline), "خط دوبله)")
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stderr[-3000:], file=sys.stderr)
        return r.returncode
    print("OK ->", args.out, os.path.getsize(args.out), "bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
