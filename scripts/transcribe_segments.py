#!/usr/bin/env python3
"""Transcribe decoded FC27 commentary segment WAVs to English text.

Uses faster-whisper (CTranslate2, CPU int8) - no torch needed.
Input: directory of .wav segment files (48kHz stereo from decode_sps.py)
Output: transcript CSV + JSON + plain text, one row per segment file.
"""
import argparse, csv, json, os, sys, wave

def wav_seconds(path):
    try:
        with wave.open(path, "rb") as w:
            return w.getnframes() / float(w.getframerate() or 48000)
    except Exception:
        return 0.0

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("wav_dir")
    ap.add_argument("--out-dir", default="transcript_out")
    ap.add_argument("--model", default="small.en")
    args = ap.parse_args()

    os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
    from faster_whisper import WhisperModel

    files = sorted(f for f in os.listdir(args.wav_dir) if f.lower().endswith(".wav"))
    if not files:
        print(f"No WAV files in {args.wav_dir}", file=sys.stderr); return 2
    print(f"Transcribing {len(files)} files with model={args.model} (cpu/int8)", flush=True)
    model = WhisperModel(args.model, device="cpu", compute_type="int8")

    os.makedirs(args.out_dir, exist_ok=True)
    rows = []
    for i, name in enumerate(files, 1):
        path = os.path.join(args.wav_dir, name)
        segments, info = model.transcribe(path, beam_size=5, vad_filter=True)
        text = "".join(s.text for s in segments).strip()
        text = " ".join(text.split())
        row = {
            "file": name,
            "seconds": round(wav_seconds(path), 3),
            "language": getattr(info, "language", ""),
            "language_probability": round(float(getattr(info, "language_probability", 0.0) or 0.0), 4),
            "english_text": text,
        }
        rows.append(row)
        print(f"[{i}/{len(files)}] {name} ({row['seconds']}s) -> {text[:100]}", flush=True)

    csv_path = os.path.join(args.out_dir, "segments_transcript_en.csv")
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    with open(os.path.join(args.out_dir, "segments_transcript_en.json"), "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=1)
    with open(os.path.join(args.out_dir, "segments_transcript_en.txt"), "w", encoding="utf-8") as f:
        for r in rows:
            f.write(f"{r['file']}\t{r['seconds']}s\t{r['english_text']}\n")
    empty = sum(1 for r in rows if not r["english_text"])
    print(f"DONE rows={len(rows)} empty={empty} csv={csv_path}", flush=True)
    return 0

if __name__ == "__main__":
    sys.exit(main())
