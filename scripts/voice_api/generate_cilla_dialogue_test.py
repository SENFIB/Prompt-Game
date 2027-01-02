#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
generate_cilla_dialogue_test.py — Cilla Lite v2 real-dialogue test (5 project lines).

Picks 5 representative EXISTING lines from the project dialogue data
(scripts/dubbing/dub_script.json + extra_waves.json, canonical text from
dub_texts.json), covering the project's 5 emotion contexts, and renders them
through the real Oncilla/Cilla API (model id "cilla-lite" = Cilla Lite v2)
using the existing character->voice assignments (gender-preserved).

Outputs (work/output/tests/cilla_dialogue/):
  01..05_*.wav            individual lines (24 kHz mono 16-bit WAV from API)
  comparison_cilla_dialogue_5.wav   the five samples in order, 0.7 s gaps
  manifest.json           per-line + run-level record (status, credits, ids)
  report.md               technical report (auth, model, voices, emotion map,
                          credits, limitations)
  STATUS.md               only when the key is missing/rejected (how to fix)

Usage:
  python scripts/voice_api/generate_cilla_dialogue_test.py --dry-run
  python scripts/voice_api/generate_cilla_dialogue_test.py            # needs CILLA_API_KEY env var

Exit codes: 0 ok | 2 not configured / auth failed | 3 insufficient credits | 4 partial failure
The API key is read ONLY from the CILLA_API_KEY environment variable and is
never printed, logged, or written to any output file.
"""
import argparse
import hashlib
import json
import math
import os
import re
import sys
import time
import wave as wavmod
from array import array
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)

from base import ProviderError, SynthJob, tagged_text  # noqa: E402
from cilla import VOICES, CillaAdapter  # noqa: E402

MODEL_DISPLAY = "cilla-lite (Cilla Lite v2)"
ENV_VAR = "CILLA_API_KEY"

# Character -> Cilla voice (gender-preserved). Gender in the script data is
# authoritative: if a line's gender conflicts with its character family, the
# gender fallback voice is used and the rule is recorded in the manifest.
CHARACTER_VOICE = {
    "female_formal": "parisa",
    "female_expressive": "mana",
    "male_calm": "milad",
    "male_epic": "shahin",
    "male_drama": "shahin",
}
GENDER_FALLBACK = {"F": "mahtab", "M": "milad"}
FEMALE_CHARS = {"female_formal", "female_expressive"}

# Emotion director: requested emotion -> Cilla API delivery.
# The API natively supports only [happy]/[angry]/[sad] inline tags (+intensity)
# and [pause Xs]. fear/anxiety/surprise/urgency have NO native tag; they are
# approximated as documented below (never invented API parameters).
EMOTION_DIRECTOR = {
    "calm_conversation":    dict(tag=None,    intensity=0.0,  temperature=0.30, note="Neutral delivery, default temperature."),
    "confidence_authority": dict(tag=None,    intensity=0.0,  temperature=0.25, note="Neutral but steadier (lower temperature = firmer, calmer authority)."),
    "urgency_tension":      dict(tag="angry", intensity=0.85, temperature=0.50, note="Urgency -> [angry] high intensity + short pauses between clauses."),
    "happiness_excitement": dict(tag="happy", intensity=0.85, temperature=0.45, note="Native [happy] tag."),
    "surprise_shock":       dict(tag="happy", intensity=0.65, temperature=0.55, note="Surprise has no native tag -> approximated with [happy] on the punchline question; narration stays neutral."),
    # Requested labels that do not occur in this game's script yet (kept for completeness):
    "anger":     dict(tag="angry", intensity=0.90, temperature=0.50, note="Native [angry] tag."),
    "happiness": dict(tag="happy", intensity=0.85, temperature=0.45, note="Native [happy] tag."),
    "fear":      dict(tag="sad",   intensity=0.60, temperature=0.70, note="No native fear tag -> [sad] mid intensity + ellipses/pauses + higher temperature (approximation)."),
    "anxiety":   dict(tag="sad",   intensity=0.50, temperature=0.65, note="No native anxiety tag -> [sad] low-mid + higher temperature (approximation)."),
    "sadness":   dict(tag="sad",   intensity=0.85, temperature=0.35, note="Native [sad] tag."),
    "surprise":  dict(tag="happy", intensity=0.65, temperature=0.55, note="Approximation via [happy] (see surprise_shock)."),
    "neutral":   dict(tag=None,    intensity=0.0,  temperature=0.30, note="No tag."),
    "urgency":   dict(tag="angry", intensity=0.85, temperature=0.50, note="Approximation via [angry] + pauses (see urgency_tension)."),
}

# The five picks: one per project emotion context. Deterministic by wave_id.
PICKS = [
    dict(n=1, wave_id="921908", slug="calm_neutral", mode="plain"),
    dict(n=2, wave_id="921547", slug="confidence_authority", mode="plain"),
    dict(n=3, wave_id="818900", slug="urgency_dispatch", mode="split_angry",
         split_marker="، درخواست", pause_s=0.3),
    dict(n=4, wave_id="922260", slug="happiness_excitement", mode="whole_tag"),
    dict(n=5, wave_id="786636", slug="surprise_shock", mode="last_sentence_tag"),
]


def load_dialogue():
    """Merge script+extras by wave_id; canonical text from dub_texts.json."""
    dub_dir = os.path.join(ROOT, "scripts", "dubbing")
    texts = json.load(open(os.path.join(dub_dir, "dub_texts.json"), encoding="utf-8"))
    merged = {}
    for fname in ("dub_script.json", "extra_waves.json"):
        for e in json.load(open(os.path.join(dub_dir, fname), encoding="utf-8")):
            merged[str(e["wave_id"])] = e
    for wid, e in merged.items():
        e["_canonical_text"] = texts.get(wid, e.get("fa", ""))
    return merged


def voice_for(entry):
    """(voice_id, rule_note) — character voice if gender-consistent, else gender fallback."""
    char = entry.get("character") or ""
    gender = (entry.get("gender") or "").upper()
    char_is_female = char in FEMALE_CHARS
    if char in CHARACTER_VOICE and ((gender == "F") == char_is_female):
        return CHARACTER_VOICE[char], f"character '{char}' (gender-consistent)"
    fb = GENDER_FALLBACK.get(gender, "milad")
    return fb, (f"gender-authoritative fallback: character='{char}' but gender='{gender}' "
                f"in script data")


def build_segments(pick, text, director):
    """Return (job_kwargs, api_tag_label). Modes: plain | whole_tag | split_angry | last_sentence_tag."""
    tag = director["tag"]
    mode = pick["mode"]
    if mode == "whole_tag" and tag:
        return dict(emotion=tag, intensity=director["intensity"]), tag
    if mode == "split_angry" and tag:
        marker = pick["split_marker"]
        assert marker in text, f"split marker {marker!r} not in text of wave {pick['wave_id']}"
        head, tail = text.split(marker, 1)
        segs = [(tag, 0.9, head + "،"), ("pause", pick.get("pause_s", 0.3)),
                (tag, 0.8, "درخواست" + tail)]
        return dict(segments=segs), tag
    if mode == "last_sentence_tag" and tag:
        sentences = [s for s in re.split(r"(?<=[.!؟])\s+", text.strip()) if s]
        assert len(sentences) >= 2, "need at least 2 sentences for last_sentence_tag"
        segs = [(None, 0, s) for s in sentences[:-1]] + [(tag, 0.7, sentences[-1])]
        return dict(segments=segs), f"{tag} on final sentence only"
    return dict(), "neutral (no tag)"


def build_plan(model):
    dialogue = load_dialogue()
    plan = []
    for pick in PICKS:
        entry = dialogue[pick["wave_id"]]
        text = entry["_canonical_text"]
        assert text, f"empty canonical text for wave {pick['wave_id']}"
        director = EMOTION_DIRECTOR[entry["emotion"]]
        voice, rule = voice_for(entry)
        kw, tag_label = build_segments(pick, text, director)
        job = SynthJob(text=text, voice_id=voice, temperature=director["temperature"],
                       model=model, **kw)
        tagged = tagged_text(job)
        fname = f'{pick["n"]:02d}_{pick["slug"]}_{pick["wave_id"]}_{voice}.wav'
        plan.append(dict(
            pick=pick, entry=entry, text=text, voice=voice, voice_rule=rule,
            director=director, tag_label=tag_label, job=job, tagged_text=tagged,
            filename=fname, chars_sent=len(tagged),
        ))
    return plan


def wav_info(path):
    """Verify a WAV: RIFF/params, frames, duration, non-silence RMS. Stdlib only."""
    info = {"ok": False}
    try:
        with wavmod.open(path, "rb") as w:
            info.update(channels=w.getnchannels(), sample_width=w.getsampwidth(),
                        sample_rate=w.getframerate(), frames=w.getnframes())
            frames = w.readframes(w.getnframes())
        arr = array("h")
        arr.frombytes(frames[: len(frames) - (len(frames) % 2)])
        if sys.byteorder == "big":
            arr.byteswap()
        rms = (sum(int(x) * int(x) for x in arr) / max(len(arr), 1)) ** 0.5 if arr else 0.0
        info["duration_s"] = round(info["frames"] / info["sample_rate"], 3) if info["sample_rate"] else 0
        info["rms_dbfs"] = round(20 * math.log10(rms / 32768), 1) if rms > 0 else None
        info["sha256"] = hashlib.sha256(open(path, "rb").read()).hexdigest()[:16]
        info["bytes"] = os.path.getsize(path)
        info["ok"] = (info["channels"] == 1 and info["sample_width"] == 2
                      and info["sample_rate"] == 24000 and info["frames"] > 2400 and rms > 0)
    except Exception as e:  # noqa: BLE001 - record and move on
        info["error"] = f"{type(e).__name__}: {e}"[:200]
    return info


def concat_with_silence(paths, out_path, gap_s=0.7):
    """Concatenate mono 24 kHz 16-bit WAVs with gap_s of silence between them."""
    silence = b"\x00\x00" * int(gap_s * 24000)
    chunks = []
    for p in paths:
        with wavmod.open(p, "rb") as w:
            assert (w.getnchannels(), w.getsampwidth(), w.getframerate()) == (1, 2, 24000), p
            chunks.append(w.readframes(w.getnframes()))
    with wavmod.open(out_path, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(24000)
        for i, c in enumerate(chunks):
            if i:
                out.writeframes(silence)
            out.writeframes(c)
    return out_path


def clean_err(e):
    return str(e)[:300]


def write_report(out_dir, run, lines, plan_by_file):
    usage_b, usage_a = run.get("usage_before"), run.get("usage_after")
    def credits_of(u):
        try:
            return u["credits"]
        except Exception:
            return None
    consumed = run.get("credits_consumed")
    rows = []
    for ln in lines:
        rows.append(
            f'| {ln["index"]} | {ln["wave_id"]} | {ln["character"]} ({ln["gender"]}) '
            f'| {ln["cilla_voice"]} | {ln["project_emotion"]} -> {ln["api_delivery"]} '
            f'| {ln["status"]} | {ln.get("duration_s", "-")} | {ln.get("credits", "-")} '
            f'| `{ln["audio_file"]}` |')
    plan_note = run.get("plan_note", "")
    md = f"""# Cilla v2 Dialogue Test — Technical Report

Generated: {run['generated_at_utc']} · Model: **{MODEL_DISPLAY}** (`{run['model']}`) ·
Auth env var: `{ENV_VAR}` (value never logged) · Auth result: **{run['auth_status']}**

## Summary
- Real API authentication: **{run['auth_status']}** {plan_note}
- Lines requested: 5 existing project dialogue lines (one per project emotion context)
- Lines generated & verified: {run['ok_count']}/5
- Credits consumed (sum of per-request `X-Cilla-Credits`): {consumed}
- Usage before: {credits_of(usage_b)} · after: {credits_of(usage_a)}

## Files
| # | wave | character (gender) | Cilla voice | emotion: project -> API | status | dur s | credits | file |
|---|------|--------------------|-------------|--------------------------|--------|-------|---------|------|
{chr(10).join(rows)}

Comparison file: `comparison_cilla_dialogue_5.wav` (the five samples in order, 0.7 s silence between).

## Emotion support (requested -> Cilla API reality)
The official API natively supports only `[happy]`, `[angry]`, `[sad]` inline tags
(optional `:intensity`) and `[pause Xs]`. There is **no native fear, anxiety,
surprise or urgency tag**; those are approximated, documented per line:

| Project/requested emotion | Cilla delivery used | Native? |
|---|---|---|
| calm_conversation | neutral, temperature 0.30 | n/a (no tag) |
| confidence_authority | neutral, temperature 0.25 (steadier) | n/a (no tag) |
| urgency_tension / urgency | `[angry]` 0.8–0.9 + `[pause 0.3s]` between clauses, temp 0.50 | approximation |
| happiness_excitement / happiness | `[happy:0.85]`, temp 0.45 | native |
| surprise_shock / surprise | narration neutral; final question `[happy:0.7]` | approximation |
| anger | `[angry:0.9]` | native (director mapping, unused by these 5 picks) |
| sadness | `[sad:0.85]` | native (director mapping, unused by these 5 picks) |
| fear | `[sad:0.6]` + pauses + temp 0.70 | approximation (director mapping) |
| anxiety | `[sad:0.5]` + temp 0.65 | approximation (director mapping) |
| neutral | no tag | native |

Character->voice map (gender-preserved, from existing script assignments):
female_formal->parisa, female_expressive->mana, male_calm->milad,
male_epic->shahin, male_drama->shahin; gender fallback F->mahtab, M->milad.

## API basis (verified against official docs, app.oncillaai.com/docs)
- Base URL `https://api.oncillaai.com`; auth header `x-api-key` (or Bearer) from `{ENV_VAR}`.
- `POST /v1/tts` -> WAV 24 kHz mono 16-bit; documented fields only (unknown fields = HTTP 400).
- Models: `cilla-lite` (Cilla Lite v2, best quality, 1 credit/character) and `cilla-mini` (0.7/char).
- Voices: parisa, mana, mahtab, neda (female); milad, shahin (male). All on both models.
- Costs reported via `X-Cilla-Credits` / `X-Request-ID` response headers; balance via `GET /v1/usage` (free).
- Errors: 400 bad input, 401 key, 402 credits exhausted, 413 too large, 429 concurrency (Retry-After), 500/503.

## Audio verification performed
Each output was checked with the stdlib WAV parser: RIFF container, 1 channel,
16-bit samples, 24000 Hz, non-zero frames, non-silent RMS. Results are in
`manifest.json` (duration, bytes, sha256 prefix per file). **No listening/quality
judgment is claimed by this script** — naturalness must be evaluated by ear.

## Limitations
- Free plan: 10,000 credits/month, **1 concurrent request** (this test is sequential),
  and **non-commercial use only** — a commercial game release needs a paid plan (Starter+) or written permission.
- No native fear/anxiety/surprise/urgency tags (approximations above); no speech-rate control in the API.
- Max 5,000 characters per request (all 5 lines are far below).
- Vendor states generated audio carries an inaudible watermark.
- This run used the sandbox/CI network path; if generation fails, see `STATUS.md` in this folder.

## How to (re)run
- Local: set `{ENV_VAR}` in your shell, then
  `python scripts/voice_api/generate_cilla_dialogue_test.py`
- CI: repository secret `{ENV_VAR}` (Settings -> Secrets and variables -> Actions),
  then push a change to this script/workflow or dispatch the workflow. The key must never be committed.
"""
    path = os.path.join(out_dir, "report.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write(md)
    return path


def finish(out_dir, run, lines, plan_by_file, comparison_path=None):
    manifest = dict(run)
    manifest["lines"] = lines
    manifest["comparison_file"] = os.path.basename(comparison_path) if comparison_path else None
    with open(os.path.join(out_dir, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=1)
    write_report(out_dir, run, lines, plan_by_file)


def base_line_record(item):
    e = item["entry"]
    return {
        "index": item["pick"]["n"],
        "audio_file": item["filename"],
        "wave_id": item["pick"]["wave_id"],
        "text_id": e.get("text_id"),
        "character": e.get("character"),
        "gender": e.get("gender"),
        "speaker_is_radio": e.get("is_radio"),
        "project_emotion": e.get("emotion"),
        "requested_role": item["pick"]["slug"],
        "cilla_voice": item["voice"],
        "voice_rule": item["voice_rule"],
        "voice_gender": VOICES[item["voice"]]["gender"],
        "model": item["job"].model,
        "api_delivery": item["tag_label"],
        "emotion_intensity": item["director"]["intensity"],
        "temperature": item["job"].temperature,
        "director_note": item["director"]["note"],
        "text": item["text"],
        "tagged_text_sent": item["tagged_text"],
        "characters_sent": item["chars_sent"],
        "generation_status": "pending",
    }


def main():
    ap = argparse.ArgumentParser(description="Cilla Lite v2 dialogue test (5 existing project lines)")
    ap.add_argument("--dry-run", action="store_true", help="print plan + credit estimate; no key/network")
    ap.add_argument("--model", default="cilla-lite", choices=("cilla-lite", "cilla-mini"))
    ap.add_argument("--out", default=os.path.join(ROOT, "work", "output", "tests", "cilla_dialogue"))
    ap.add_argument("--gap", type=float, default=0.7, help="silence seconds between comparison samples")
    args = ap.parse_args()

    plan = build_plan(args.model)
    est = sum(i["chars_sent"] for i in plan) if args.model == "cilla-lite" else \
        __import__("math").ceil(sum(i["chars_sent"] for i in plan) * 0.7)
    print(f"Cilla dialogue test plan — model {MODEL_DISPLAY}, {len(plan)} lines, "
          f"~{est} credits estimated (tagged char count, upper bound)")
    for item in plan:
        e = item["entry"]
        print(f'  {item["pick"]["n"]}. wave {item["pick"]["wave_id"]} [{e["emotion"]}] '
              f'{e["character"]}({e["gender"]}) -> {item["voice"]} | {item["tag_label"]} | '
              f'temp={item["job"].temperature} | {item["chars_sent"]} chars')
        print(f'     text: {item["text"][:90]}')

    if args.dry_run:
        print("DRY RUN: no requests sent.")
        return 0

    os.makedirs(args.out, exist_ok=True)
    run = {
        "generated_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "model": args.model,
        "model_display": MODEL_DISPLAY,
        "auth_env_var": ENV_VAR,
        "auth_status": "unknown",
        "usage_before": None,
        "usage_after": None,
        "credits_consumed": None,
        "estimated_credits": est,
        "ok_count": 0,
    }
    lines = [base_line_record(i) for i in plan]
    plan_by_file = {i["filename"]: i for i in plan}

    key = os.environ.get(ENV_VAR, "")
    if not key:
        run["auth_status"] = "not_configured"
        run["plan_note"] = ("(CILLA_API_KEY env var is empty in this environment)")
        for ln in lines:
            ln["generation_status"] = "not_configured"
            ln["status"] = "not_configured"
        finish(args.out, run, lines, plan_by_file)
        status_md = (
            "# Cilla test NOT run — API key not configured\n\n"
            f"The environment variable `{ENV_VAR}` is empty here, so no API call was made.\n\n"
            "Configure the rotated key in exactly one of these places (never in source code or git):\n\n"
            "1. **GitHub Actions (this pipeline):** repo *SENFIB/Game-Mod* -> Settings -> "
            "Secrets and variables -> Actions -> New repository secret -> name `CILLA_API_KEY`, "
            "value = your rotated `cilla_...` key. Then re-push any change to "
            "`scripts/voice_api/generate_cilla_dialogue_test.py` or the workflow (push-trigger), "
            "or dispatch the workflow after it lands on the default branch.\n"
            "2. **Your own machine:** `export CILLA_API_KEY=...` (PowerShell: `$env:CILLA_API_KEY=\"...\"`), "
            "then run `python scripts/voice_api/generate_cilla_dialogue_test.py`.\n\n"
            "Key creation/rotation: https://app.oncillaai.com/keys\n"
        )
        with open(os.path.join(args.out, "STATUS.md"), "w", encoding="utf-8") as f:
            f.write(status_md)
        print(f"\nERROR: {ENV_VAR} is not set. Wrote manifest.json/report.md/STATUS.md to {args.out}")
        print("See STATUS.md for exactly where to configure the key.")
        return 2

    adapter = CillaAdapter(args.model)
    try:
        run["usage_before"] = adapter.usage()
        run["auth_status"] = "ok"
        run["plan_note"] = f"(plan: {run['usage_before'].get('plan', {})})"
    except ProviderError as e:
        run["auth_status"] = f"failed (HTTP {e.status})"
        run["plan_note"] = f"({clean_err(e)})"
        for ln in lines:
            ln["generation_status"] = "auth_failed"
            ln["status"] = f"auth_failed HTTP {e.status}"
            ln["error"] = clean_err(e)
        finish(args.out, run, lines, plan_by_file)
        print(f"\nERROR: authentication/usage check failed: {clean_err(e)}")
        return 2

    remaining = run["usage_before"].get("credits", {}).get("remaining", 0)
    if est > remaining:
        run["auth_status"] = "ok but insufficient credits"
        run["plan_note"] = f"(need ~{est}, remaining {remaining}; try --model cilla-mini)"
        for ln in lines:
            ln["generation_status"] = "insufficient_credits"
            ln["status"] = "insufficient_credits"
        finish(args.out, run, lines, plan_by_file)
        print(f"\nERROR: estimated {est} credits > remaining {remaining}. Nothing generated.")
        return 3

    total_credits = 0.0
    ok_paths = []
    for item, ln in zip(plan, lines):
        out_path = os.path.join(args.out, item["filename"])
        try:
            res = adapter.synthesize(item["job"], out_path=out_path)
            ln["credits"] = res.credits
            ln["request_id"] = res.request_id
            ln["cached"] = res.cached
            total_credits += res.credits
            info = wav_info(out_path)
            ln.update({f"wav_{k}": v for k, v in info.items()})
            if info.get("ok"):
                ln["generation_status"] = "ok"
                ln["status"] = "ok"
                ln["duration_s"] = info["duration_s"]
                ok_paths.append(out_path)
            else:
                ln["generation_status"] = "verification_failed"
                ln["status"] = "verification_failed"
                ln["error"] = str(info.get("error", "WAV checks failed"))[:300]
            print(f'OK {item["filename"]} status={ln["status"]} credits={res.credits} '
                  f'dur={ln.get("duration_s")} req={res.request_id}')
        except ProviderError as e:
            ln["generation_status"] = "failed"
            ln["status"] = f"failed HTTP {e.status}"
            ln["error"] = clean_err(e)
            print(f'FAIL {item["filename"]}: HTTP {e.status} {clean_err(e)}')
        except Exception as e:  # noqa: BLE001
            ln["generation_status"] = "failed"
            ln["status"] = "failed"
            ln["error"] = clean_err(e)
            print(f'FAIL {item["filename"]}: {clean_err(e)}')
        time.sleep(0.5)  # be gentle with the 1-concurrent free-plan limit

    run["credits_consumed"] = total_credits
    run["ok_count"] = sum(1 for ln in lines if ln["generation_status"] == "ok")
    try:
        run["usage_after"] = adapter.usage()
    except Exception as e:  # noqa: BLE001
        run["usage_after"] = {"error": clean_err(e)}

    comparison_path = None
    if len(ok_paths) == len(plan):
        comparison_path = concat_with_silence(
            ok_paths, os.path.join(args.out, "comparison_cilla_dialogue_5.wav"), gap_s=args.gap)
        ci = wav_info(comparison_path)
        print(f"Comparison WAV: {comparison_path} ({ci.get('duration_s')} s, valid={ci.get('ok')})")

    finish(args.out, run, lines, plan_by_file, comparison_path)
    print(f"\nDone: {run['ok_count']}/{len(plan)} ok, credits consumed={total_credits}. "
          f"Manifest/report in {args.out}")
    return 0 if run["ok_count"] == len(plan) else 4


if __name__ == "__main__":
    sys.exit(main())
