"""Rule-based Persian grapheme-to-phoneme (G2P) and Finglish transliteration.

Design goals
------------
* Never silently "fix" a word: every rule is either lexical (dictionary) or
  explicit, and uncertain conversions are returned with ``confidence < 1``.
* Persian script is largely phonemic, so the letter table below is accurate for
  consonants and long vowels.  Short vowels (a/e/o) are *not* written in modern
  Persian, so they are the main source of ambiguity; unknown words are flagged
  rather than guessed loudly.
* Finglish (Latin-script Persian) is transliterated to Persian script first and
  then run through the same G2P, so an English TTS engine is never fed Persian
  words.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .normalize import PERSIAN_WORD_RE, normalize_persian

# --- Iranian Persian letter -> IPA ------------------------------------------
# "و" and "ی" are deliberately NOT in this table: they are ambiguous between
# consonant and vowel and are resolved contextually in _transcribe_word.
CONSONANTS = {
    "ب": "b", "پ": "p", "ت": "t", "ث": "s", "ج": "d͡ʒ", "چ": "t͡ʃ",
    "ح": "h", "خ": "x", "د": "d", "ذ": "z", "ر": "ɾ", "ز": "z", "ژ": "ʒ",
    "س": "s", "ش": "ʃ", "ص": "s", "ض": "z", "ط": "t", "ظ": "z", "ع": "ʔ",
    "غ": "ɢ", "ف": "f", "ق": "ɢ", "ک": "k", "گ": "ɡ", "ل": "l", "م": "m",
    "ن": "n", "ه": "h",
}
# Long-vowel digraphs (checked before single letters).  "وا" is the long
# vowel in خواهر، خواندن، خوار، ...
LONG_VOWELS = {
    "آ": "ɒː", "ای": "iː", "او": "uː", "وا": "ɒː",
}
# Letters that can act as vowel carriers; used to decide whether a following
# "و"/"ی" is a consonant (/v/, /j/) or a vowel (/u/, /i/).
_VOWEL_LETTERS = {"ا", "آ", "و", "ی"}

# Common words whose short vowels are not predictable from the script.
# Keep this list small and data-driven; the editable dictionary is the place to
# grow it for game-specific vocabulary.
_LEXICON = {
    "زنده": "zende", "است": "æst", "هست": "hæst", "نیست": "nist",
    "خانه": "xɒːne", "کتاب": "kætɒːb", "مرد": "mærd", "زن": "zæn",
    "بزرگ": "bozorg", "کوچک": "kuːt͡ʃek", "خوب": "xub", "بد": "bæd",
    "آب": "ɒːb", "آتش": "ɒːtæʃ", "سبک": "sæbæk", "سنگین": "sænɡin",
    "دوست": "duːst", "من": "mæn", "تو": "to", "او": "uː", "ما": "mɒː",
    "شما": "ʃomɒː", "آن": "ɒːn", "این": "in", "آنها": "ɒːnhɒː",
    "اون": "un", "اونا": "unɒː", "اینا": "inɒː",
    "می": "mi", "نمی": "næmi", "هم": "hæm", "با": "bɒː", "از": "æz",
    "به": "be", "در": "dær", "بر": "bær", "که": "ke", "و": "væ",
    "چه": "t͡ʃe", "چرا": "t͡ʃerɒː", "کجا": "ko:d͡ʒɒː", "کی": "kiː",
    "چطور": "t͡ʃetowɾ", "الان": "ɒːlɒːn", "اینجا": "ind͡ʒɒː", "آنجا": "ɒːnd͡ʒɒː",
    "خدا": "xodɒː", "سلام": "sælɒːm", "تشکر": "tæʃækkoɾ", "بله": "bæle",
    "نه": "næ", "شاید": "ʃɒːjæd", "بیابان": "biːjɒːbɒːn",
    # Time words (short vowels are not predictable from the script).
    "امروز": "emɾuz", "فردا": "fæɾdɒː", "دیروز": "diɾuz",
    "حالا": "hɒːlɒː", "روز": "ɾuz", "شب": "ʃæb",
    # Verb forms whose final vowel is unwritten.
    "دارم": "dɒːɾam", "داری": "dɒːɾi", "داره": "dɒːɾe",
    "داریم": "dɒːɾim", "دارید": "dɒːɾid", "دارند": "dɒːɾænd",
    "آمد": "æmæd", "آمدند": "æmædænd", "آمدیم": "æmædim", "آمدی": "æmædi",
    "اومد": "umæd", "اومدن": "umædæn",
    "ام": "am", "ای": "i", "تا": "tɒː",
    # Common function words.
    "چون": "t͡ʃun", "اگر": "æɡæɾ", "ولی": "væɾi", "اما": "æmɒː",
    "همه": "hæme", "هیچ": "hit͡ʃ", "هر": "hæɾ", "خود": "xod",
    "یک": "jek", "دو": "do", "سه": "se", "چهار": "t͡ʃehɒːɾ",
    "پنج": "pænd͡ʒ", "شش": "ʃæʃ", "هفت": "hæft", "هشت": "hæʃt",
    "ده": "de", "صد": "sæd", "هزار": "hezɒːɾ",
    "مردم": "mæɾdom", "شهر": "ʃæhɾ", "جنگ": "d͡ʒæŋɡ",
    "بازی": "bɒːzi", "زندگی": "zendegi", "خیلی": "xejli",
    "نور": "nuːɾ", "خوش": "xoʃ", "خواهم": "xɒːhæm",
    "خواندن": "xɒːndæn", "خواه": "xɒːh", "ویروس": "viɾus",
    "ایست": "ist", "ایستاده": "istɒːde",
    # Game characters / names.
    "دیکن": "deacon", "دوون": "deacon", "بوزر": "boozer", "کوپلند": "copeland",
}

# --- Finglish -> Persian script ---------------------------------------------
# Longest match first.  Ambiguity is unavoidable; confidence is reduced when a
# sequence is not in the table.
_FINGLISH_PAIRS = {
    "zh": "ژ", "gh": "غ", "kh": "خ", "sh": "ش", "ch": "چ", "th": "ث",
    "dh": "ذ", "aa": "ا", "ee": "ی", "oo": "و", "ou": "و",
}
_FINGLISH_SINGLE = {
    "a": "ا", "e": "ِ", "o": "ُ", "i": "ی", "u": "و", "b": "ب", "p": "پ",
    "t": "ت", "s": "س", "j": "ج", "h": "ه", "d": "د", "r": "ر", "z": "ز",
    "f": "ف", "k": "ک", "g": "گ", "l": "ل", "m": "م", "n": "ن", "v": "و",
    "y": "ی", "w": "و", "q": "ق",
}
_FINGLISH_WORDS = {
    "salam": "سلام", "khob": "خوب", "khoob": "خوب", "chetori": "چطوری",
    "chetor": "چطور", "mamnoon": "ممنون", "mamnun": "ممنون", "lotfan": "لطفا",
    "bale": "بله", "na": "نه", "are": "آره", "vali": "ولی", "amma": "اما",
    "zendeh": "زنده", "zende": "زنده", "zendegi": "زندگی", "khoda": "خدا",
    "khodah": "خدا", "dust": "دوست", "dost": "دوست", "baba": "بابا",
    "madar": "مادر", "baraye": "برای", "bedun": "بدون", "bedoon": "بدون",
    "inja": "اینجا", "onja": "آنجا", "koja": "کجا", "kojaj": "کجا",
    "chi": "چی", "chie": "چی", "chara": "چرا", "chera": "چرا",
    "hale": "حال", "halet": "حالت", "kheili": "خیلی", "kheyli": "خیلی",
    "bhsh": "باشه", "basho": "باشه", "bash": "باش", "migan": "میگن",
    "nemigon": "نمیگن", "parvaneh": "پروانه", "bazi": "بازی", "bazi": "بازی",
    "hey": "هی", "ari": "آره", "na": "نه", "chera": "چرا",
}


@dataclass
class G2PResult:
    ipa: str
    phonemes: list[str] = field(default_factory=list)
    confidence: float = 1.0
    warnings: list[str] = field(default_factory=list)
    used_dictionary: bool = False


def _split_morphemes(word: str) -> list[str]:
    """Split on ZWNJ, which marks morpheme boundaries in Persian."""
    return [part for part in re.split("[​‌]", word) if part]


# Words whose final heh is a real /h/, not an ezafe carrier.
_NO_EZAFE = {
    "ما", "شما", "این", "آن", "اون", "اینا", "اونا", "های", "ها", "هاست",
    "خود", "چه", "نه", "آه", "اوه", "بله", "نه", "هان", "های",
}


def _transcribe_word(word: str) -> tuple[str, float, list[str]]:
    """Transcribe one Persian word to IPA."""
    warnings: list[str] = []
    if not word:
        return "", 1.0, warnings
    if word in _LEXICON:
        return _LEXICON[word], 1.0, warnings

    # Explicit ezafe marker: "خانهٔ" -> "خانه" + /je/.  Only the hamza (U+0654)
    # is stripped; the heh stays and carries the ezafe vowel.
    if word.endswith("هٔ"):
        base, confidence, base_warnings = _transcribe_word(word[:-1])
        return base + "je", confidence, base_warnings

    ipa: list[str] = []
    index = 0
    length = len(word)
    prev_letter = ""  # last source letter consumed (for و/ی context)
    while index < length:
        two = word[index : index + 2]
        ch = word[index]
        # Long-vowel digraphs first (آ، ای، او، وا).
        if two in LONG_VOWELS:
            ipa.append(LONG_VOWELS[two])
            prev_letter = two[-1]
            index += 2
            continue
        # "و": /v/ word-initially or after a vowel letter, otherwise /u/.
        #   خوب -> xub, امروز -> emɾuz, ورود -> voɾud, نوع -> novʔ
        if ch == "و":
            ipa.append("v" if index == 0 or prev_letter in _VOWEL_LETTERS else "u")
            prev_letter = ch
            index += 1
            continue
        # "ی": /j/ word-initially or after a vowel letter, otherwise /i/.
        #   یخ -> jæx, ایران -> iːɾɒːn, کتابی -> ketɒːbi, می -> mi
        if ch == "ی":
            ipa.append("j" if index == 0 or prev_letter in _VOWEL_LETTERS else "i")
            prev_letter = ch
            index += 1
            continue
        # Bare alef: a short-vowel carrier word-initially (امروز، احمد),
        # a long vowel elsewhere (کتاب، خدا، بابا، تا).
        if ch == "ا":
            ipa.append("æ" if index == 0 else "ɒː")
            prev_letter = ch
            index += 1
            continue
        if ch in CONSONANTS:
            ipa.append(CONSONANTS[ch])
            prev_letter = ch
            index += 1
            continue
        if ch in LONG_VOWELS:  # single آ
            ipa.append(LONG_VOWELS[ch])
            prev_letter = ch
            index += 1
            continue
        if ch in "‌":
            index += 1
            continue
        # Unknown character: keep a placeholder so QA can flag it.
        ipa.append("?")
        warnings.append(f"unknown character {ch!r} in {word!r}")
        prev_letter = ch
        index += 1
    if "?" in ipa:
        return "".join(ipa), 0.2, warnings
    # Short vowels are not written in modern Persian, so a rule-based reading
    # is a guess; lower confidence so QA can review it.
    return "".join(ipa), 0.75, warnings


def _needs_ezafe(previous: str, current: str) -> bool:
    """Conservative ezafe heuristic.

    Only the common written pattern is handled: a word ending in a bare heh
    followed by another content word.  Explicit markers (``هٔ`` / ``ه‌ی``) are
    handled during transcription, and obvious non-ezafe words are excluded.
    """
    if previous in _NO_EZAFE or current in _NO_EZAFE:
        return False
    if previous.endswith("هٔ") or previous.endswith("ه‌ی"):
        return False
    if not previous.endswith("ه") or previous.endswith("ها"):
        return False
    # Verbal prefixes are excluded.  Single-letter "ب"/"ن" are NOT excluded
    # because they also begin many nouns (بزرگ، نور، ...).
    if current.startswith(("می", "نمی", "بی")):
        return False
    if current in {"است", "هست", "نیست", "باشد", "بود", "شد", "هستند"}:
        return False
    return True


def _read_word(
    word: str, dictionary: dict[str, str] | None
) -> tuple[str, float, bool, list[str]]:
    """Read one word (dictionary first, then morphemes, then rules)."""
    if dictionary and word in dictionary:
        return dictionary[word], 1.0, True, []
    morphemes = _split_morphemes(word)
    if len(morphemes) > 1:
        parts: list[str] = []
        confidence = 1.0
        used_dict = False
        warnings: list[str] = []
        for morpheme in morphemes:
            read, item_confidence, item_dict, item_warnings = _read_word(morpheme, dictionary)
            parts.append(read)
            confidence = min(confidence, item_confidence)
            used_dict = used_dict or item_dict
            warnings.extend(item_warnings)
        return "".join(parts), confidence, used_dict, warnings
    read, confidence, warnings = _transcribe_word(word)
    return read, confidence, False, warnings


def persian_g2p(
    text: str,
    *,
    dictionary: dict[str, str] | None = None,
    ezafe: bool = True,
    preserve_punctuation: bool = True,
) -> G2PResult:
    """Convert Persian text to a phonetic reading.

    ``dictionary`` maps word -> phonetic/IPA and has the highest priority.  The
    result is a pronunciation guide, not a respelling; the original text is
    never mutated.
    """
    text = normalize_persian(text)
    warnings: list[str] = []
    used_dict = False
    confidence = 1.0

    # Word boundaries are Persian *letters* only, so digits and punctuation
    # (e.g. the Arabic comma in "سلام،") are never swallowed into a word.
    persian_tokens = list(PERSIAN_WORD_RE.finditer(text))

    reads: list[str] = []
    for index, token in enumerate(persian_tokens):
        word = token.group(0)
        read, word_confidence, word_dict, word_warnings = _read_word(word, dictionary)
        warnings.extend(word_warnings)
        used_dict = used_dict or word_dict
        confidence = min(confidence, word_confidence)
        if ezafe and index + 1 < len(persian_tokens):
            following = persian_tokens[index + 1].group(0)
            if _needs_ezafe(word, following):
                read += "e"
        reads.append(read)

    pieces: list[str] = []
    phonemes: list[str] = []
    cursor = 0
    for token, read in zip(persian_tokens, reads):
        pieces.append(text[cursor : token.start()])
        pieces.append(read)
        phonemes.append(read)
        cursor = token.end()
    pieces.append(text[cursor:])

    return G2PResult(
        ipa="".join(pieces),
        phonemes=phonemes,
        confidence=round(confidence, 3),
        warnings=list(dict.fromkeys(warnings)),
        used_dictionary=used_dict,
    )


def finglish_to_persian(text: str) -> tuple[str, float, list[str]]:
    """Best-effort transliteration of Latin-script Persian into Persian script."""
    warnings: list[str] = []
    words = re.findall(r"[A-Za-z]+|[^A-Za-z]+", text)
    out: list[str] = []
    confidence = 1.0
    for token in words:
        if not re.match(r"[A-Za-z]", token):
            out.append(token)
            continue
        lowered = token.lower()
        if lowered in _FINGLISH_WORDS:
            out.append(_FINGLISH_WORDS[lowered])
            continue
        result: list[str] = []
        index = 0
        while index < len(token):
            pair = token[index : index + 2].lower()
            if pair in _FINGLISH_PAIRS:
                result.append(_FINGLISH_PAIRS[pair])
                index += 2
                continue
            single = token[index].lower()
            if single in _FINGLISH_SINGLE:
                result.append(_FINGLISH_SINGLE[single])
                index += 1
                continue
            result.append(token[index])
            warnings.append(f"unmapped Finglish character {token[index]!r}")
            index += 1
            confidence = min(confidence, 0.5)
        out.append("".join(result))
    return "".join(out), confidence, warnings
