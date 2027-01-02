#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
build_dub_script.py — ساخت فیلم‌نامه دوبله از داده‌های موجود پروژه.

منابع: work/output/wave_info.json (224 دیالوگ: text_id، مدت انگلیسی، F0، جنسیت)
       work/output/english_strings.csv (متن انگلیسی)
       work/output/translations_all.json (ترجمه فارسی موجود پروژه)
خروجی: scripts/dubbing/dub_script.json — برای هر خط: متن‌ها، شخصیت/رفرنس صدا،
احساس کارگردانی‌شده، تنظیمات موتور، مدت هدف.
هویت صوتی: از ۵ رفرنس واقعی مخزن HF بر اساس جنسیت و باند F0 و احساس انتخاب می‌شود؛
صدای زن هرگز از تغییر پیچ صدای مرد ساخته نمی‌شود.
"""
import csv
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, HERE)
from emotion_director import classify  # noqa: E402

CAST = {
    "female_expressive": "samples/05_shokoofandeh_expressive.wav",
    "female_formal": "samples/01_mana_cinema.wav",
    "male_epic": "samples/03_medghalchi_epic.wav",
    "male_drama": "samples/04_yakideh_drama.wav",
    "male_calm": "samples/02_tahami_long_ezafe.wav",
}


def cast_voice(gender, f0, emotion):
    if gender == "F":
        if emotion in ("anger_rage", "dramatic_shout", "fear_panic",
                       "happiness_excitement") or (f0 or 0) >= 215:
            return "female_expressive"
        return "female_formal"
    # male
    if emotion in ("calm_conversation", "sadness_grief"):
        return "male_calm"
    if (f0 or 999) <= 145:
        return "male_epic"
    return "male_drama"


def main():
    wi = json.load(open(os.path.join(ROOT, "work/output/wave_info.json"), encoding="utf-8"))
    en = {}
    with open(os.path.join(ROOT, "work/output/english_strings.csv"), encoding="utf-8") as f:
        for row in csv.DictReader(f):
            en[int(row["id_dec"])] = row["english"]
    fa = {}
    for cand in ("translations_all.json", "translations_batch2.json"):
        p = os.path.join(ROOT, "work/output", cand)
        if os.path.exists(p):
            d = json.load(open(p, encoding="utf-8"))
            fa.update({int(k): v for k, v in d.items()})

    lines, missing_fa = [], 0
    for wave_id, v in sorted(wi.items(), key=lambda kv: kv[1].get("en_dur", 0)):
        tid = int(v["text_id"])
        en_text = en.get(tid, "")
        fa_text = fa.get(tid, "")
        if not fa_text:
            missing_fa += 1
            continue
        emotion, settings, is_radio = classify(en_text)
        character = cast_voice(v.get("gender"), v.get("f0"), emotion)
        lines.append({
            "wave_id": str(wave_id),
            "text_id": tid,
            "en": en_text,
            "fa": fa_text,
            "gender": v.get("gender"),
            "f0_orig": v.get("f0"),
            "target_duration_s": v.get("en_dur"),
            "emotion": emotion,
            "settings": settings,
            "is_radio": is_radio,
            "character": character,
            "reference_file": CAST[character],
        })

    out = os.path.join(HERE, "dub_script.json")
    json.dump(lines, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    from collections import Counter
    print("lines:", len(lines), "missing_fa skipped:", missing_fa)
    print("emotions:", dict(Counter(l["emotion"] for l in lines)))
    print("cast:", dict(Counter(l["character"] for l in lines)))
    print("radio lines:", sum(l["is_radio"] for l in lines))
    print("->", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
