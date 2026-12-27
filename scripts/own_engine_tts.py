#!/usr/bin/env python3
"""MY OWN local engine (no websites, no Actions, no HF): generates the fixed
Persian cast locally in this sandbox with two engines I wire up myself:

  1) MAIN  = Piper "gyro" Persian male voice, extracted from the gyroing
     Persian-Piper-TTS-WebAssembly git repo (model.onnx + tokens.txt +
     espeak-ng-data sliced out of its .data package by the JS metadata
     offsets) and run with sherpa-onnx (pip) on CPU.
  2) CO    = tiny-ava v2 speaker 1 "voa_man" (Persian male) and
     FEM   = tiny-ava v2 speaker 2 "mana" (Persian female, real studio)
     from github.com/mallahyari/tiny-ava (cloned with git), run with
     onnxruntime using a faithful Python port of its demo/worker.js
     frontend (ByT5-style G2P -> phonemes+stress -> 84-symbol vocab).

Everything runs 100% locally: models come from `git clone` only; inference is
CPU onnxruntime/sherpa-onnx. Emotion shaping: text design + speed +
pitch_range (tiny-ava) — honest limitation: these are read-speech voices, so
excitement is conveyed by wording/punctuation/tempo, not shouting acting.

Outputs: own_engine_results/*.wav + manifest.json (phoneme debug included).
Requires: /tmp/tiny-ava (git clone), /tmp/gyro_bundle (extracted), venv with
sherpa-onnx + onnxruntime + numpy.
"""
import json, math, re, time
from pathlib import Path

import numpy as np

ROOT = Path.cwd().resolve()
OUT = ROOT / "own_engine_results"
OUT.mkdir(parents=True, exist_ok=True)
TINY_DIR = Path("/tmp/tiny-ava")
GYRO_DIR = Path("/tmp/gyro_bundle")

SR_TINY = 24000
PEAK = 0.99

# --------------------------------------------------------------------------
# tiny-ava frontend (faithful port of demo/worker.js)
# --------------------------------------------------------------------------
SYMBOLS = [
    "<pad>", "<bos>", "<eos>", "<sp>", "<unk>",
    ",", ".", "?", "!", ";", ":", '"', "'", "(", ")", "—", "…",
    "p", "b", "t", "d", "k", "ɡ", "f", "v", "θ", "ð", "s", "z", "ʃ", "ʒ", "h",
    "m", "n", "ŋ", "l", "ɹ", "j", "w", "tʃ", "dʒ", "ɾ", "ʔ", "q", "x", "r",
    "ə", "ɐ", "ɚ", "ᵻ", "ɪ", "i", "iː", "ɛ", "æ", "ʌ", "ɑː", "ɔ", "ɔː", "ʊ", "uː", "ɜː",
    "eɪ", "aɪ", "ɔɪ", "oʊ", "aʊ", "iə", "oː",
    "ɑːɹ", "ɔːɹ", "oːɹ", "ɪɹ", "ɛɹ", "ʊɹ", "aɪɚ", "aɪə", "əl", "n\u0329",
    "a", "e", "o", "u", "ɑ",
]
BOS, EOS, SP, UNK = "<bos>", "<eos>", "<sp>", "<unk>"
PUNCTUATION = set(SYMBOLS[5:17])
SYMBOL_TO_ID = {s: i for i, s in enumerate(SYMBOLS)}
PHONE_SET = set(SYMBOLS[17:])
VOWELS = set(SYMBOLS[46:])

REPR1_TO_IPA = {
    "a": "a", "A": "ɑ", "e": "e", "o": "o", "i": "i", "u": "u",
    "p": "p", "b": "b", "t": "t", "d": "d", "k": "k", "g": "ɡ", "q": "q", "?": "ʔ",
    "f": "f", "v": "v", "s": "s", "z": "z", "S": "ʃ", "Z": "ʒ", ";": "ʒ", "x": "x", "h": "h",
    "C": "tʃ", "j": "dʒ", "m": "m", "n": "n", "l": "l", "r": "r", "y": "j",
}
CHAR_MAP = {
    "\u064a": "\u06cc", "\u0649": "\u06cc", "\u0643": "\u06a9", "\u0629": "\u0647",
    "\u06c0": "\u0647", "\u0623": "\u0627", "\u0625": "\u0627", "\u0671": "\u0627",
    "\u0640": "", "\u200b": "", "\u200d": "", "\ufeff": "", "\u00a0": " ",
    "،": ",", "؟": "?", "؛": ";", "«": '"', "»": '"',
    "‘": "'", "’": "'", "“": '"', "”": '"', "–": "—", "―": "—",
}
EN_LETTERS = {
    "a": "ˈeɪ", "b": "b ˈiː", "c": "s ˈiː", "d": "d ˈiː", "e": "ˈiː", "f": "ˈɛ f", "g": "dʒ ˈiː",
    "h": "ˈeɪ tʃ", "i": "ˈaɪ", "j": "dʒ ˈeɪ", "k": "k ˈeɪ", "l": "ˈɛ l", "m": "ˈɛ m", "n": "ˈɛ n",
    "o": "ˈoʊ", "p": "p ˈiː", "q": "k j ˈuː", "r": "ˈɑːɹ", "s": "ˈɛ s", "t": "t ˈiː", "u": "j ˈuː",
    "v": "v ˈiː", "w": "d ˈʌ b əl j uː", "x": "ˈɛ k s", "y": "w ˈaɪ", "z": "z ˈiː",
}
VOICES = ["parisa", "voa_man", "mana", "en_f2"]


def log(*a):
    print("[own]", *a, flush=True)


def normalize_text(text):
    s = text if isinstance(text, str) else str(text)
    import unicodedata
    s = unicodedata.normalize("NFC", s)
    s = "".join(CHAR_MAP.get(ch, ch) for ch in s)
    s = re.sub(r"[\u064b-\u064d\u0652-\u065f\u0670]", "", s)
    s = re.sub(r"\.{3,}", "…", s)
    s = re.sub(r"-{2,}|\s-\s", "—", s)
    s = re.sub(r"\u200c+", "\u200c", s)
    s = re.sub(r"\s+\u200c|\u200c\s+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _has_alnum(s):
    return any(ch.isalnum() for ch in s)


def split_sentences(text):
    cleaned = re.sub(r"[\s\ufeff]+", " ", text).strip()
    if not cleaned:
        return []
    terms = set(".!؟?…")
    closers = set("\"')\]\u00bb")
    raw, start, i, n = [], 0, 0, len(cleaned)
    while i < n:
        if cleaned[i] in terms:
            j = i + 1
            if j < n and cleaned[j] in closers:
                j += 1
            if j < n and cleaned[j] == " ":
                raw.append(cleaned[start:j].strip())
                start = j
                while start < n and cleaned[start] == " ":
                    start += 1
                i = start
                continue
        i += 1
    tail = cleaned[start:].strip()
    if tail:
        raw.append(tail)
    raw = [s for s in raw if _has_alnum(s)]
    out = []
    for s in raw:
        if len(s) <= 95:
            out.append(s)
            continue
        clauses = [c.strip() for c in re.split(r"(?<=[،,؛;:—])\s+", s)]
        clauses = [c for c in clauses if _has_alnum(c)]
        out.extend(clauses if len(clauses) > 1 else [s])
    return out


def ensure_mark(text):
    s = text.strip()
    if not s:
        return s
    return s if s[-1] in ".!؟?…،,;؛:" else s + "."


def _is_ascii_alnum(ch):
    return ch.isascii() and ch.isalnum()


def _is_digit(ch):
    return ch.isascii() and ch.isdigit()


def split_punct_chunks(text):
    pieces, start, i, n = [], 0, 0, len(text)
    while i < n:
        ch = text[i]
        if ch not in PUNCTUATION:
            i += 1
            continue
        prev = text[i - 1] if i > 0 else ""
        nxt = text[i + 1] if i + 1 < n else ""
        if ch == "'" and _is_ascii_alnum(prev) and _is_ascii_alnum(nxt):
            i += 1
            continue
        if ch in ".,:" and _is_digit(prev) and _is_digit(nxt):
            i += 1
            continue
        seg = text[start:i].strip()
        if seg:
            pieces.append([False, seg])
        pieces.append([True, ch])
        start = i + 1
        i += 1
    tail = text[start:].strip()
    if tail:
        pieces.append([False, tail])
    return pieces


def split_lang_spans(piece):
    has_fa = any("\u0600" <= ch <= "\u06ff" for ch in piece)
    has_en = any(("A" <= ch <= "Z") or ("a" <= ch <= "z") for ch in piece)
    if has_fa and not has_en:
        return [["fa", piece]]
    if has_en and not has_fa:
        return [["en", piece]]
    if not has_fa and not has_en:
        return [["fa", piece]]
    spans, cur, buf = [], None, []
    for tok in piece.split():
        lang = "fa" if any("\u0600" <= c <= "\u06ff" for c in tok) else ("en" if any(c.isalpha() and c.isascii() for c in tok) else (cur or "fa"))
        if cur and lang != cur:
            spans.append([cur, " ".join(buf)])
            buf = []
        cur = lang
        buf.append(tok)
    if buf and cur:
        spans.append([cur, " ".join(buf)])
    return spans


def byt5_encode(text):
    return [b + 3 for b in text.encode("utf-8")] + [1]


def byt5_decode(ids):
    bs = bytes(i - 3 for i in ids if 3 <= i <= 258)
    return bs.decode("utf-8", errors="replace").strip()


def repr1_to_words(repr1):
    words = []
    for raw_w in repr1.strip().split():
        if not raw_w:
            continue
        m = re.match(r"^(.*?)-(ye|e)$", raw_w)
        stem = m.group(1).replace("-", "") if (m and m.group(1)) else raw_w.replace("-", "")
        ez = m.group(2) if m else ""
        if len(stem) >= 2 and stem[0] == "?" and stem[1] in "aAeoiu":
            stem = stem[1:]
        phones, i = [], 0
        while i < len(stem):
            if stem[i] == "z" and i + 1 < len(stem) and stem[i + 1] == "h":
                phones.append(["ʒ", 0])
                i += 2
                continue
            ipa = REPR1_TO_IPA.get(stem[i])
            if ipa:
                phones.append([ipa, 0])
            i += 1
        for k in range(len(phones) - 1, -1, -1):
            if phones[k][0] in VOWELS:
                phones[k][1] = 1
                break
        if ez:
            for ch in ez:
                ipa = REPR1_TO_IPA.get(ch)
                if ipa:
                    phones.append([ipa, 2 if ipa in VOWELS else 0])
        if phones:
            words.append(phones)
    return words


def en_rule_fallback(word):
    out, i = [], 0
    simple = {"a": "æ", "b": "b", "c": "k", "d": "d", "e": "ɛ", "f": "f", "g": "ɡ", "h": "h",
              "i": "ɪ", "j": "dʒ", "k": "k", "l": "l", "m": "m", "n": "n", "o": "ɑː", "p": "p",
              "q": "k", "r": "ɹ", "s": "s", "t": "t", "u": "ʌ", "v": "v", "w": "w", "x": "k s",
              "y": "j", "z": "z"}
    while i < len(word):
        r = word[i:]
        if r.startswith("tion"):
            out += ["ʃ", "ə", "n"]; i += 4
        elif r.startswith("ch"):
            out.append("tʃ"); i += 2
        elif r.startswith("sh"):
            out.append("ʃ"); i += 2
        elif r.startswith("th"):
            out.append("θ"); i += 2
        elif r.startswith("ph"):
            out.append("f"); i += 2
        elif r.startswith("ng"):
            out.append("ŋ"); i += 2
        elif r.startswith("ee") or r.startswith("ea"):
            out.append("iː"); i += 2
        elif r.startswith("oo"):
            out.append("uː"); i += 2
        elif r.startswith("ou") or r.startswith("ow"):
            out.append("aʊ"); i += 2
        elif r.startswith("ai") or r.startswith("ay"):
            out.append("eɪ"); i += 2
        elif r.startswith("ck"):
            out.append("k"); i += 2
        else:
            mm = simple.get(word[i])
            if mm:
                out += mm.split(" ")
            i += 1
    return " ".join(out)


class TinyAva:
    def __init__(self):
        import onnxruntime as ort
        so = ort.SessionOptions()
        so.intra_op_num_threads = 2
        self.enc = ort.InferenceSession(str(TINY_DIR / "demo/assets/g2p/g2p_encoder.onnx"),
                                        sess_options=so, providers=["CPUExecutionProvider"])
        self.dec = ort.InferenceSession(str(TINY_DIR / "demo/assets/g2p/g2p_decoder.onnx"),
                                        sess_options=so, providers=["CPUExecutionProvider"])
        self.tts = ort.InferenceSession(str(TINY_DIR / "models/v2/tiny-ava-v2.onnx"),
                                        sess_options=so, providers=["CPUExecutionProvider"])
        self.en_lex = {}
        lex = TINY_DIR / "demo/assets/lexicon_en.tsv"
        if lex.exists():
            for line in lex.read_text(encoding="utf-8", errors="replace").splitlines():
                t = line.find("\t")
                if t > 0:
                    self.en_lex[line[:t]] = line[t + 1:].strip()
        log("tiny-ava sessions loaded")

    def run_fa_g2p(self, clause, max_len=256):
        ids = byt5_encode(clause)
        attn = np.ones((1, len(ids)), dtype=np.int64)
        enc = self.enc.run(None, {"input_ids": np.array([ids], dtype=np.int64),
                                  "attention_mask": attn})[0]
        dec_ids = [0]
        for _ in range(max_len):
            logits = self.dec.run(None, {
                "decoder_input_ids": np.array([dec_ids], dtype=np.int64),
                "encoder_hidden_states": enc,
                "encoder_attention_mask": attn})[0]
            best = int(np.argmax(logits[0, len(dec_ids) - 1]))
            if best == 1:
                break
            dec_ids.append(best)
        return byt5_decode(dec_ids[1:])

    def english_to_words(self, span):
        spaced = re.sub(r"([a-z])([A-Z])", r"\1 \2", span)
        words = []
        for m in re.finditer(r"[A-Za-z]+(?:'[A-Za-z]+)?", spaced):
            w, low = m.group(0), m.group(0).lower()
            ipa = self.en_lex.get(low)
            if not ipa:
                if (2 <= len(w) <= 4 and w == w.upper() and not any(c in "AEIOU" for c in w)) or low in (
                        "ai", "ui", "ux", "id", "os", "tv", "pc", "ok", "ft"):
                    ipa = " ".join(EN_LETTERS[c] for c in low if c in EN_LETTERS)
                elif low.endswith("s") and low[:-1] in self.en_lex:
                    ipa = self.en_lex[low[:-1]] + " z"
                elif low.endswith("ing") and (low[:-3] in self.en_lex or low[:-3] + "e" in self.en_lex):
                    ipa = self.en_lex.get(low[:-3]) or self.en_lex.get(low[:-3] + "e")
                    ipa = ipa + " ɪ ŋ"
                elif low.endswith("ed") and (low[:-2] in self.en_lex or low[:-2] + "e" in self.en_lex):
                    ipa = self.en_lex.get(low[:-2]) or self.en_lex.get(low[:-2] + "e")
                    ipa = ipa + " d"
                else:
                    ipa = en_rule_fallback(low)
            units = []
            for u in ipa.split():
                if not u:
                    continue
                lvl = 0
                if u.startswith("ˈ"):
                    lvl, u = 1, u[1:]
                elif u.startswith("ˌ"):
                    lvl, u = 2, u[1:]
                if u in PHONE_SET:
                    units.append([u, lvl])
            if units:
                words.append(units)
        return words

    def phonemize_sentence(self, sentence):
        norm = normalize_text(ensure_mark(sentence))
        syms, stress = [BOS], [0]
        for is_punct, val in split_punct_chunks(norm):
            if is_punct:
                if syms[-1] != val and val in SYMBOL_TO_ID:
                    syms.append(val)
                    stress.append(0)
                continue
            for lang, span in split_lang_spans(val):
                words = repr1_to_words(self.run_fa_g2p(span)) if lang == "fa" else self.english_to_words(span)
                for w in words:
                    if syms[-1] in PHONE_SET or syms[-1] == UNK:
                        syms.append(SP)
                        stress.append(0)
                    for ph, lvl in w:
                        syms.append(ph if ph in PHONE_SET else UNK)
                        stress.append(lvl if ph in PHONE_SET else 0)
        syms.append(EOS)
        stress.append(0)
        if not any(s in PHONE_SET for s in syms):
            return None
        return [SYMBOL_TO_ID[s] for s in syms], stress, " ".join(syms)

    @staticmethod
    def _limit_peak(wave, peak=PEAK):
        m = float(np.max(np.abs(wave))) if len(wave) else 0.0
        if m <= peak or m == 0:
            return wave
        return wave * (peak / m)

    def speak(self, text, voice_id=0, speed=1.0, pitch_shift=0.0, pitch_range=1.05):
        waves, phones_all = [], []
        for sent in split_sentences(text):
            ph = self.phonemize_sentence(sent)
            if ph is None:
                continue
            ids, stress, syms = ph
            phones_all.append(syms)
            n = len(ids)
            out = self.tts.run(None, {
                "tokens": np.array([ids], dtype=np.int64),
                "stress": np.array([stress], dtype=np.int64),
                "voice": np.array([voice_id], dtype=np.int64),
                "speed": np.array([speed], dtype=np.float32),
                "pitch_shift": np.array([pitch_shift], dtype=np.float32),
                "pitch_range": np.array([pitch_range], dtype=np.float32),
            })[0]
            waves.append(self._limit_peak(np.asarray(out, dtype=np.float32).reshape(-1)))
        gap = np.zeros(int(SR_TINY * 0.10), dtype=np.float32)
        parts = []
        for i, w in enumerate(waves):
            if i:
                parts.append(gap)
            parts.append(w)
        audio = np.concatenate(parts) if parts else np.zeros(0, dtype=np.float32)
        return audio, SR_TINY, "\n".join(phones_all)


# --------------------------------------------------------------------------
# gyro piper male via sherpa-onnx
# --------------------------------------------------------------------------
def load_gyro():
    import sherpa_onnx
    model_cfg = sherpa_onnx.OfflineTtsModelConfig()
    model_cfg.vits.model = str(GYRO_DIR / "model.onnx")
    model_cfg.vits.tokens = str(GYRO_DIR / "tokens.txt")
    model_cfg.vits.data_dir = str(GYRO_DIR / "espeak-ng-data")
    model_cfg.vits.lexicon = ""
    model_cfg.provider = "cpu"
    model_cfg.num_threads = 2
    cfg = sherpa_onnx.OfflineTtsConfig()
    cfg.model = model_cfg
    tts = sherpa_onnx.OfflineTts(cfg)
    log("gyro sherpa tts loaded, sample_rate:", tts.sample_rate)

    def speak(text, speed=1.0):
        a = tts.generate(text, sid=0, speed=float(speed))
        return np.asarray(a.samples, dtype=np.float32).reshape(-1), int(a.sample_rate), ""

    return speak


# --------------------------------------------------------------------------
# metrics + wav writer
# --------------------------------------------------------------------------
def f0_median(y, sr):
    y = np.asarray(y, dtype=np.float64).reshape(-1)
    frame, hop = 2048, 512
    min_lag, max_lag = max(2, int(sr / 400)), int(sr / 50)
    vals = []
    for st in range(0, max(0, len(y) - frame), hop):
        seg = y[st:st + frame]
        seg = seg - seg.mean()
        if float(np.sqrt(np.mean(seg ** 2))) < 0.02:
            continue
        ac = np.correlate(seg, seg, mode="full")[len(seg) - 1:]
        if len(ac) <= max_lag or ac[0] <= 0:
            continue
        lag = min_lag + int(np.argmax(ac[min_lag:max_lag]))
        if ac[lag] > 0.3 * ac[0]:
            vals.append(sr / lag)
    return round(float(np.median(vals)), 1) if len(vals) >= 3 else None


def metrics(y, sr):
    y = np.asarray(y, dtype=np.float32).reshape(-1)
    rms = float(np.sqrt(np.mean(y ** 2))) if len(y) else 0.0
    frame = max(1, int(sr * 0.025))
    nfr = len(y) // frame
    dyn = 0.0
    if nfr > 4:
        fr = y[:nfr * frame].reshape(nfr, frame)
        dyn = float(np.std(np.log(np.sqrt(np.mean(fr ** 2, axis=1) + 1e-12) + 1e-9)))
    return {"duration_s": round(len(y) / sr, 3) if sr else 0,
            "sample_rate": sr,
            "rms_db": round(20 * math.log10(rms + 1e-12), 1),
            "logrms_std": round(dyn, 4),
            "f0_median_hz": f0_median(y, sr)}


def write_wav(path, y, sr):
    import wave as wavlib
    y = np.clip(np.asarray(y, dtype=np.float32).reshape(-1), -1.0, 1.0)
    peak = float(np.max(np.abs(y))) if len(y) else 0.0
    if peak > 1e-6:
        y = y * (0.95 / peak)
    pcm = (y * 32767).astype(np.int16)
    with wavlib.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())
    return y


# --------------------------------------------------------------------------
# cast jobs
# --------------------------------------------------------------------------
JOBS = [
    # MAIN = gyro piper male (sherpa)
    dict(file="MAIN_neutral.wav", engine="gyro", char="MAIN", emotion="neutral",
         text="توپ به سمت دروازه می‌رود و بازیکن با پای راست شوت می‌زند.", speed=1.0),
    dict(file="MAIN_goal.wav", engine="gyro", char="MAIN", emotion="goal_excitement",
         text="گل! گلللل! توپ رفت توی دروازه!", speed=1.05),
    dict(file="MAIN_anger.wav", engine="gyro", char="MAIN", emotion="anger",
         text="این چه دفاعی است؟ چرا توپ را لو می‌دهی؟!", speed=1.08),
    dict(file="MAIN_fear.wav", engine="gyro", char="MAIN", emotion="fear_anxiety",
         text="اوووه... نزدیک بود! توپ به تیر دروازه خورد!", speed=1.12),
    dict(file="MAIN_sadness.wav", engine="gyro", char="MAIN", emotion="sadness",
         text="گل خوردیم... حیف شد.", speed=0.9),
    # CO = tiny-ava voa_man (male)
    dict(file="CO_neutral.wav", engine="tiny", char="CO", emotion="neutral", voice_id=1,
         text="تیم میزبان نیمهٔ دوم را خیلی بهتر شروع کرده است.", speed=1.0, pitch_range=1.05),
    dict(file="CO_surprise.wav", engine="tiny", char="CO", emotion="surprise", voice_id=1,
         text="وای! این ضربه را باور نمی‌کنم!", speed=1.05, pitch_range=1.25),
    dict(file="CO_fear.wav", engine="tiny", char="CO", emotion="fear", voice_id=1,
         text="مواظب باش... مواظب باش، دارد نزدیک می‌شود!", speed=1.12, pitch_range=1.15),
    # FEM = tiny-ava mana (female, real studio)
    dict(file="FEM_neutral.wav", engine="tiny", char="FEM", emotion="neutral", voice_id=2,
         text="هواداران تیم‌شان را با تمام وجود تشویق می‌کنند.", speed=1.0, pitch_range=1.05),
    dict(file="FEM_excitement.wav", engine="tiny", char="FEM", emotion="excitement", voice_id=2,
         text="چه بازی هیجانی‌ای شده! گل دوم هم از راه رسید!", speed=1.06, pitch_range=1.2),
    dict(file="FEM_sadness.wav", engine="tiny", char="FEM", emotion="sadness", voice_id=2,
         text="چه حیف... این موقعیت طلایی از دست رفت.", speed=0.92, pitch_range=0.95),
]
COMPARE_MAIN = ["MAIN_neutral.wav", "MAIN_anger.wav", "MAIN_goal.wav", "MAIN_fear.wav", "MAIN_sadness.wav"]


def main():
    t0 = time.time()
    manifest = {"engine": "own local engine: sherpa-onnx piper-gyro (MAIN) + tiny-ava v2 onnxruntime port of demo/worker.js (CO voa_man, FEM mana)",
                "sources": "git clone github.com/mallahyari/tiny-ava + gyroing/Persian-Piper-TTS-WebAssembly; 100% local CPU inference",
                "results": []}
    engines = {}
    try:
        ta = TinyAva()
        engines["tiny"] = ta
    except Exception as e:
        import traceback
        log("tiny-ava load FAILED:", type(e).__name__, str(e)[:200])
        manifest["results"].append({"status": f"tiny load FAILED {type(e).__name__}: {str(e)[:200]}",
                                    "traceback_tail": traceback.format_exc()[-1000:]})
    try:
        engines["gyro"] = load_gyro()
    except Exception as e:
        import traceback
        log("gyro load FAILED:", type(e).__name__, str(e)[:200])
        manifest["results"].append({"status": f"gyro load FAILED {type(e).__name__}: {str(e)[:200]}",
                                    "traceback_tail": traceback.format_exc()[-1000:]})

    generated = {}
    for job in JOBS:
        rec = {k: job.get(k) for k in ("file", "char", "emotion", "text", "speed", "pitch_range", "voice_id")}
        rec["engine"] = job["engine"]
        try:
            t1 = time.time()
            if job["engine"] == "gyro":
                speak = engines["gyro"]
                y, sr, _ = speak(job["text"], speed=job.get("speed", 1.0))
            else:
                ta = engines["tiny"]
                y, sr, phones = ta.speak(job["text"], voice_id=job.get("voice_id", 0),
                                         speed=job.get("speed", 1.0),
                                         pitch_range=job.get("pitch_range", 1.05))
                rec["phones"] = phones
                rec["voice_name"] = VOICES[job.get("voice_id", 0)]
            if len(y) < sr // 4:
                raise RuntimeError(f"output too short: {len(y)} samples @ {sr}Hz")
            yy = write_wav(OUT / job["file"], y, sr)
            generated[job["file"]] = (yy, sr)
            rec.update({"status": "ok", "gen_seconds": round(time.time() - t1, 2), "metrics": metrics(yy, sr)})
            log(job["file"], rec["metrics"])
        except Exception as e:
            import traceback
            rec.update({"status": f"FAILED {type(e).__name__}: {str(e)[:240]}",
                        "traceback_tail": traceback.format_exc()[-1200:]})
            log(job["file"], "FAILED", type(e).__name__, str(e)[:200])
        manifest["results"].append(rec)
        (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")

    # MAIN comparison (one source voice, emotions back-to-back)
    try:
        seq = [generated[f] for f in COMPARE_MAIN if f in generated]
        if seq:
            sr = seq[0][1]
            gap = np.zeros(int(sr * 0.5), dtype=np.float32)
            parts = []
            for i, (yy, _) in enumerate(seq):
                if i:
                    parts.append(gap)
                parts.append(yy)
            comp = np.concatenate(parts)
            write_wav(OUT / "comparison_MAIN_emotions.wav", comp, sr)
            manifest["comparison"] = {"file": "comparison_MAIN_emotions.wav",
                                      "order": [f for f in COMPARE_MAIN if f in generated],
                                      "metrics": metrics(comp, sr)}
            log("comparison done:", manifest["comparison"])
    except Exception as e:
        manifest["comparison_error"] = f"{type(e).__name__}: {str(e)[:200]}"

    manifest["total_seconds"] = round(time.time() - t0, 1)
    (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    ok = sum(1 for r in manifest["results"] if r.get("status") == "ok")
    log("done. ok:", ok, "/", len(JOBS), "seconds:", manifest["total_seconds"])


if __name__ == "__main__":
    main()
