#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
emotion_director.py — کارگردان احساس: از روی متن انگلیسی هر خط، احساس صحنه،
شدت اجرا (exaggeration/temperature موتور Chatterbox) و درمان صوتی (رادیویی/نجوا)
را تعیین می‌کند. هیچ تنظیم یکسانی برای همه خطوط اعمال نمی‌شود.

نگاشت احساس -> تنظیمات موتور در محدوده پشتیبانی‌شده چک‌پوینت فارسی (۰٫۲۵ تا ۰٫۷۰):
  anger_rage        0.70   fear_panic       0.68   urgency_tension   0.66
  dramatic_shout    0.70   happiness_exc.   0.65   surprise_shock    0.62
  suspicion_host.   0.58   sarcasm_frustr.  0.55   confidence_auth.  0.50
  sadness_grief     0.42   calm_conv.       0.40   whisper_quiet     0.30
پلیس رادیو: پرچم جداگانه؛ در پس‌پردازش نویز استاتیک + باند صوتی رادیویی اعمال می‌شود.
"""

EMOTION_SETTINGS = {
    # emotion: (exaggeration, temperature, note)
    "anger_rage":          (0.70, 0.65, "خشم/نفرت: فریاد خشن"),
    "dramatic_shout":      (0.70, 0.62, "فریاد نمایشی"),
    "fear_panic":          (0.68, 0.66, "ترس/وحشت/اضطراب"),
    "urgency_tension":     (0.66, 0.62, "فوریت و تنش"),
    "happiness_excitement": (0.65, 0.62, "شادی/هیجان/اشتیاق"),
    "surprise_shock":      (0.62, 0.64, "تعجب/شوک"),
    "suspicion_hostility": (0.58, 0.58, "سوءظن/خصومت سرد"),
    "sarcasm_frustration": (0.55, 0.60, "کنایه/کلافگی"),
    "confidence_authority": (0.50, 0.55, "اعتماد/اقتدار/فرمان"),
    "sadness_grief":       (0.42, 0.55, "غم/سوگ/ناامیدی"),
    "calm_conversation":   (0.40, 0.55, "مکالمه آرام طبیعی"),
    "whisper_quiet":       (0.30, 0.50, "نجوا/گفتار آرام احساسی"),
}

KEYWORDS = {
    "anger_rage": ["damn", "bastard", "hate you", "kill you", "shut up", "idiot",
                   "stupid", "son of a bitch", "you'll pay", "i'll kill", "furious"],
    "fear_panic": ["oh god", "please no", "help me", "i'm scared", "afraid",
                   "terrified", "panic", "don't hurt", "not again", "trapped"],
    "sadness_grief": ["i'm sorry", "forgive me", "he's gone", "she's gone", "they died",
                      "he died", "she died", "lost everything", "miss you", "goodbye",
                      "too late", "nothing left"],
    "happiness_excitement": ["we did it", "yes!", "finally", "fantastic", "awesome",
                             "congratulations", "unbelievable!", "woo", "i love it"],
    "surprise_shock": ["what?!", "oh my god", "unbelievable", "impossible", "how did you",
                       "no way", "what the hell", "i can't believe"],
    "suspicion_hostility": ["you're lying", "tell me the truth", "where were you",
                            "explain yourself", "i don't trust", "you're not telling"],
    "sarcasm_frustration": ["oh great", "just great", "just perfect", "thanks a lot",
                            "brilliant", "yeah right", "of course"],
    "confidence_authority": ["confirm", "acknowledged", "copy that", "all units",
                             "by order", "command", "lieutenant", "sergeant",
                             "you will", "fall back", "stand down", "positive id"],
    "urgency_tension": ["immediately", "right now", "hurry", "emergency", "urgent",
                        "backup", "shots fired", "officer down", "mayday", "code 3",
                        "in pursuit", "hot pursuit", "get there"],
    "whisper_quiet": ["whisper", "quietly", "softly", "don't speak", "keep your voice down"],
}

RADIO_HINTS = ["dispatch", "all units", "unit ", "10-", "roger", "copy", "pursuit",
               "base ", "headquarters", "central", "et a", "eta", "en route",
               "officer has", "suspect vehicle", "radio check", "over."]


def classify(en_text):
    """(emotion, settings_dict, is_radio) را از متن انگلیسی یک خط برمی‌گرداند."""
    t = (en_text or "").strip()
    low = t.lower()
    scores = {e: 0.0 for e in EMOTION_SETTINGS if e != "dramatic_shout"}
    for emo, words in KEYWORDS.items():
        for w in words:
            if w in low:
                scores[emo] += 2.0
    excl = t.count("!")
    ques = t.count("?")
    letters = [c for c in t if c.isalpha()]
    caps_ratio = (sum(1 for c in letters if c.isupper()) / len(letters)) if letters else 0.0
    if excl >= 2 or caps_ratio > 0.4:
        scores["dramatic_shout"] = 3.0 + excl
    elif excl == 1:
        scores["urgency_tension"] += 1.0
        scores["confidence_authority"] += 0.5
    if ques >= 1 and ("what" in low or "how" in low):
        scores["surprise_shock"] += 1.0
    best = max(scores, key=scores.get)
    if scores[best] < 1.0:
        best = "calm_conversation"
    is_radio = any(h in low for h in RADIO_HINTS)
    exag, temp, note = EMOTION_SETTINGS[best]
    return best, {
        "exaggeration": exag,
        "temperature": temp,
        "cfg_weight": 0.50,
        "repetition_penalty": 1.6,
        "min_p": 0.05,
        "note_fa": note,
        "scores_top": {k: round(v, 1) for k, v in sorted(scores.items(), key=lambda kv: -kv[1])[:3]},
    }, is_radio
