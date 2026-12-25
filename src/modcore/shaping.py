"""Persian/Arabic logical-to-visual text conversion.

The game integration in this repository is deliberately *not* assuming that a
renderer will perform Arabic shaping.  This module provides two paths:

* ``arabic-reshaper`` + ``python-bidi`` (recommended; full Unicode support), and
* a standard-library fallback for ordinary Persian UI strings.

The fallback implements contextual Arabic forms, lam-alef ligatures, ZWNJ,
and the weak/neutral/implicit/reordering rules needed by single-line Persian
UI text.  It intentionally does not pretend to be a complete implementation
of explicit bidi embeddings/overrides.  Install the optional dependencies for
those uncommon controls.

The visual string is intended for a renderer that does **not** apply its own
Arabic shaping.  If a game renderer does shape text itself, pre-shaped text
must not be fed to it a second time; verify this with the actual game build.
"""

from __future__ import annotations

import unicodedata

# ---------------------------------------------------------------------------
# Bidirectional character helpers
# ---------------------------------------------------------------------------


def is_rtl_char(ch: str) -> bool:
    """Return whether *ch* is a strong right-to-left character.

    Unicode's bidi property is used instead of a broad Arabic code-point
    range: digits, percent signs and punctuation in the Arabic block are not
    strong RTL letters and must not be reversed as such.
    """
    if not ch:
        return False
    if ch == "\u200f":  # RIGHT-TO-LEFT MARK
        return True
    if ch == "\u200e":  # LEFT-TO-RIGHT MARK
        return False
    return unicodedata.bidirectional(ch) in {"R", "AL"}


def has_rtl(text: str) -> bool:
    """Return true when *text* contains a strong RTL character."""
    return any(is_rtl_char(c) for c in text)


# ---------------------------------------------------------------------------
# Arabic presentation forms, generated from the Unicode character database
# ---------------------------------------------------------------------------
# Hand-written numeric tables are easy to get wrong (isolated/final/initial/
# medial forms are not in a uniform order).  Unicode names provide a compact,
# auditable source for the forms used by the fallback.


def _form_codepoint(name: str, form: str) -> int | None:
    try:
        return ord(unicodedata.lookup(f"{name} {form} FORM"))
    except KeyError:
        return None


_FORMS: dict[int, tuple[int, int, int, int]] = {}
_JOINING_TYPE: dict[int, str] = {}

# Logical Arabic letters live in these blocks.  Presentation-form blocks are
# intentionally not scanned: they are output, not input to be shaped again.
_LOGICAL_ARABIC_BLOCKS = (
    (0x0600, 0x06FF),
    (0x0750, 0x077F),
    (0x08A0, 0x08FF),
    (0x1EE00, 0x1EEFF),
)

for _lo, _hi in _LOGICAL_ARABIC_BLOCKS:
    for _cp in range(_lo, _hi + 1):
        _name = unicodedata.name(chr(_cp), "")
        if not _name.startswith("ARABIC LETTER "):
            continue
        _iso = _form_codepoint(_name, "ISOLATED")
        if _iso is None:
            continue
        _fin = _form_codepoint(_name, "FINAL") or _iso
        _ini = _form_codepoint(_name, "INITIAL") or _iso
        _med = _form_codepoint(_name, "MEDIAL") or _iso
        _FORMS[_cp] = (_iso, _fin, _ini, _med)

        _can_prev = _fin != _iso or _med != _iso
        _can_next = _ini != _iso or _med != _iso
        if _can_prev and _can_next:
            _JOINING_TYPE[_cp] = "D"  # dual joining
        elif _can_prev:
            _JOINING_TYPE[_cp] = "R"  # joins to the preceding logical letter
        elif _can_next:
            _JOINING_TYPE[_cp] = "L"  # left-joining (rare in Arabic)
        else:
            _JOINING_TYPE[_cp] = "C"  # non-joining


# Lam-alef ligatures.  They are right-joining in the ordinary Persian case:
# they can attach to a preceding letter, but do not attach to the following
# letter.  The final/isolated forms are the ones needed by this fallback.
_LAM_ALEF: dict[int, tuple[int, int, int, int]] = {}
for _alef_cp, _ligature_name in (
    (0x0627, "ARABIC LIGATURE LAM WITH ALEF"),
    (0x0622, "ARABIC LIGATURE LAM WITH ALEF WITH MADDA ABOVE"),
    (0x0623, "ARABIC LIGATURE LAM WITH ALEF WITH HAMZA ABOVE"),
    (0x0625, "ARABIC LIGATURE LAM WITH ALEF WITH HAMZA BELOW"),
):
    _iso = _form_codepoint(_ligature_name, "ISOLATED")
    if _iso is None:
        continue
    _fin = _form_codepoint(_ligature_name, "FINAL") or _iso
    _ini = _form_codepoint(_ligature_name, "INITIAL") or _iso
    _med = _form_codepoint(_ligature_name, "MEDIAL") or _iso
    _LAM_ALEF[_alef_cp] = (_iso, _fin, _ini, _med)


ZWJ = "\u200d"
ZWNJ = "\u200c"


def is_connector_char(ch: str) -> bool:
    """Return true for a logical Arabic letter that can participate in joining."""
    return bool(ch) and ord(ch) in _JOINING_TYPE and _JOINING_TYPE[ord(ch)] != "C"


def is_break_for_join(ch: str) -> bool:
    """Return true when *ch* breaks an Arabic joining run."""
    if not ch:
        return True
    cp = ord(ch)
    if cp in (0x20, 0x09, 0x0A, 0x0D, 0x200C, 0x00A0):
        return True
    return cp not in _JOINING_TYPE or _JOINING_TYPE[cp] == "C"


# Form indices used by the sequential reshaping algorithm.  They match the
# isolated/initial/medial/final ordering, not the numeric Unicode code points.
_ISO = 0
_INITIAL = 1
_MEDIAL = 2
_FINAL = 3
_RAW = -1
_ZWJ_CP = 0x200D
_TATWEEL_CP = 0x0640
_SPECIAL_JOINING_CPS = {_ZWJ_CP, _TATWEEL_CP}


def _is_combining_mark(ch: str) -> bool:
    return unicodedata.category(ch) in {"Mn", "Mc", "Me"}


def _can_connect_prev(cp: int) -> bool:
    return cp in _SPECIAL_JOINING_CPS or _JOINING_TYPE.get(cp) in {"R", "D"}


def _can_connect_next(cp: int) -> bool:
    return cp in _SPECIAL_JOINING_CPS or _JOINING_TYPE.get(cp) in {"L", "D"}


def _can_connect_both(cp: int) -> bool:
    return cp in _SPECIAL_JOINING_CPS or _JOINING_TYPE.get(cp) == "D"


def _forms_for_cp(cp: int) -> list[str]:
    """Return isolated, initial, medial, final glyphs for a logical letter."""
    if cp in _SPECIAL_JOINING_CPS:
        return [chr(cp)] * 4
    iso, fin, ini, med = _FORMS[cp]
    return [chr(iso), chr(ini), chr(med), chr(fin)]


def _new_entry(cp: int, form: int, source: int, marks: list[str] | None = None) -> dict:
    return {"cp": cp, "form": form, "source": source, "marks": marks or []}


def _reshape_fallback(text: str) -> str:
    """Apply contextual Arabic/Persian forms without external packages.

    This follows the sequential joining model used by Arabic reshapers.  ZWJ
    participates as a joining control and is removed after shaping; ZWNJ is a
    visible non-joining control and remains in the logical output.  Combining
    marks are retained and attached to the nearest preceding output unit.
    Direct lam-alef pairs are converted after the ordinary forms are known.
    """
    if not text:
        return text

    entries: list[dict] = []
    leading_marks: list[str] = []

    for source, ch in enumerate(text):
        cp = ord(ch)
        if _is_combining_mark(ch):
            if entries:
                entries[-1]["marks"].append(ch)
            else:
                leading_marks.append(ch)
        elif cp in _SPECIAL_JOINING_CPS or cp in _FORMS:
            if not entries:
                entries.append(_new_entry(cp, _ISO, source))
            else:
                previous = entries[-1]
                previous_cp = previous["cp"]
                previous_form = previous["form"]
                if (
                    previous_form == _RAW
                    or not _can_connect_prev(cp)
                    or not _can_connect_next(previous_cp)
                    or (previous_form == _FINAL and not _can_connect_both(previous_cp))
                ):
                    entries.append(_new_entry(cp, _ISO, source))
                elif previous_form == _ISO:
                    previous["form"] = _INITIAL
                    entries.append(_new_entry(cp, _FINAL, source))
                else:
                    previous["form"] = _MEDIAL
                    entries.append(_new_entry(cp, _FINAL, source))
        else:
            # Latin, digits, punctuation, ZWNJ, and other unsupported input
            # break a joining run but remain in the output.
            entries.append(_new_entry(cp, _RAW, source))

        # ZWJ is useful only while it participates in shaping.  If it becomes
        # the penultimate entry, remove it and carry any marks to the following
        # unit, matching the visual placement of the reference reshaper.
        if len(entries) > 1 and entries[-2]["cp"] == _ZWJ_CP:
            removed = entries.pop(-2)
            if removed["marks"]:
                entries[-1]["marks"] = removed["marks"] + entries[-1]["marks"]

    if entries and entries[-1]["cp"] == _ZWJ_CP:
        removed = entries.pop()
        if removed["marks"]:
            if entries:
                entries[-1]["marks"] = removed["marks"] + entries[-1]["marks"]
            else:
                leading_marks = removed["marks"] + leading_marks

    # Lam-alef ligatures are non-overlapping direct pairs.  Work backwards so
    # deleting the alef entry does not invalidate the remaining source indices.
    pairs = [
        index
        for index in range(len(text) - 1)
        if ord(text[index]) == 0x0644 and ord(text[index + 1]) in _LAM_ALEF
    ]
    for index in reversed(pairs):
        lam_entry_index = next(
            (i for i, entry in enumerate(entries) if entry["source"] == index), None
        )
        if lam_entry_index is None or lam_entry_index + 1 >= len(entries):
            continue
        alef_entry_index = lam_entry_index + 1
        lam_entry = entries[lam_entry_index]
        alef_entry = entries[alef_entry_index]
        # Do not ligate across ZWJ or another visible character.  This avoids
        # reproducing index-alignment bugs in some third-party reshapers.
        if alef_entry["source"] != index + 1:
            continue
        if lam_entry["form"] == _RAW or alef_entry["form"] == _RAW:
            continue
        lam_form = lam_entry["form"]
        alef_form = alef_entry["form"]
        if lam_form in {_ISO, _INITIAL}:
            ligature_form = _ISO if alef_form in {_ISO, _FINAL} else _INITIAL
        else:
            ligature_form = _FINAL if alef_form in {_ISO, _FINAL} else _MEDIAL
        iso, fin, ini, med = _LAM_ALEF[ord(text[index + 1])]
        ligature_cp = [iso, ini, med, fin][ligature_form]
        entries[lam_entry_index] = _new_entry(
            ligature_cp,
            _RAW,  # already a presentation-form glyph
            index,
            lam_entry["marks"] + alef_entry["marks"],
        )
        del entries[alef_entry_index]

    output: list[str] = list(leading_marks)
    for entry in entries:
        if entry["form"] == _RAW:
            output.append(chr(entry["cp"]))
        else:
            output.append(_forms_for_cp(entry["cp"])[entry["form"]])
        output.extend(entry["marks"])
    return "".join(output)


# ---------------------------------------------------------------------------
# Standard-library bidi fallback
# ---------------------------------------------------------------------------
# This is the single-level-run portion of UAX #9 (W1-W7, N1-N2, I1-I2 and
# L2), plus the usual mirrored brackets.  It covers the text used by Persian
# menus, including Persian/European numbers and embedded Latin words.  Full
# explicit embedding support is provided by python-bidi when installed.

_EXPLICIT_BIDI_TYPES = {"RLE", "LRE", "RLO", "LRO", "PDF", "LRI", "RLI", "FSI", "PDI"}
_REMOVED_BIDI_TYPES = _EXPLICIT_BIDI_TYPES | {"BN"}
_NEUTRAL_TYPES = {"B", "S", "WS", "ON"}

# Common mirrored pairs.  The fallback leaves less common mirrored characters
# unchanged; python-bidi has the complete mirror table.
_MIRRORED = {
    "(": ")",
    ")": "(",
    "[": "]",
    "]": "[",
    "{": "}",
    "}": "{",
    "<": ">",
    ">": "<",
    "«": "»",
    "»": "«",
    "‹": "›",
    "›": "‹",
}


def _embedding_direction(level: int) -> str:
    return "L" if level % 2 == 0 else "R"


def _base_level(text: str) -> int:
    for ch in text:
        bidi_type = unicodedata.bidirectional(ch)
        if bidi_type in {"R", "AL"}:
            return 1
        if bidi_type == "L":
            return 0
    return 0


def _contains_explicit_bidi(text: str) -> bool:
    return any(unicodedata.bidirectional(ch) in _EXPLICIT_BIDI_TYPES for ch in text)


def _bidi_single_line(text: str) -> str:
    base = _base_level(text)
    chars = [
        {
            "ch": ch,
            "orig": unicodedata.bidirectional(ch),
            "type": unicodedata.bidirectional(ch),
            "level": base,
        }
        for ch in text
    ]
    # X9: formatting controls do not produce visible glyphs in the visual
    # result.  Explicit embedding levels are rejected by the public wrapper.
    chars = [c for c in chars if c["orig"] not in _REMOVED_BIDI_TYPES]
    if not chars:
        return ""

    sor = _embedding_direction(base)

    # W1-W3: nonspacing marks, European numbers after AL, and AL -> R.
    prev_strong = sor
    prev_type = sor
    for item in chars:
        bidi_type = item["type"]
        if bidi_type == "NSM":
            bidi_type = prev_type
            item["type"] = bidi_type
        if bidi_type == "EN" and prev_strong == "AL":
            bidi_type = "AN"
            item["type"] = bidi_type
        if bidi_type in {"R", "L", "AL"}:
            prev_strong = bidi_type
        prev_type = bidi_type
    for item in chars:
        if item["type"] == "AL":
            item["type"] = "R"

    # W4: separators between numbers of the same type.
    for index in range(1, len(chars) - 1):
        bidi_type = chars[index]["type"]
        previous = chars[index - 1]["type"]
        following = chars[index + 1]["type"]
        if bidi_type == "ES" and previous == following == "EN":
            chars[index]["type"] = "EN"
        if bidi_type == "CS" and previous == following and previous in {"AN", "EN"}:
            chars[index]["type"] = previous

    # W5: European terminators adjacent to a European number.
    for index, item in enumerate(chars):
        if item["type"] != "EN":
            continue
        left = index - 1
        while left >= 0 and chars[left]["type"] == "ET":
            chars[left]["type"] = "EN"
            left -= 1
        right = index + 1
        while right < len(chars) and chars[right]["type"] == "ET":
            chars[right]["type"] = "EN"
            right += 1

    # W6.
    for item in chars:
        if item["type"] in {"ET", "ES", "CS"}:
            item["type"] = "ON"

    # W7: European numbers following a strong L become L.
    prev_strong = sor
    for item in chars:
        bidi_type = item["type"]
        if bidi_type == "EN" and prev_strong == "L":
            item["type"] = "L"
        if bidi_type in {"L", "R"}:
            prev_strong = bidi_type

    # N1/N2.  Numbers influence surrounding neutrals as R.
    extended = [{"type": sor}] + chars + [{"type": sor}]
    sequence_start: int | None = None
    previous_strong = ""
    for index, item in enumerate(extended):
        if item["type"] in _NEUTRAL_TYPES:
            if sequence_start is None:
                sequence_start = index
                previous_strong = extended[index - 1]["type"]
            continue
        if sequence_start is None:
            continue
        following_strong = item["type"]
        left_strong = previous_strong
        if left_strong in {"AN", "EN"}:
            left_strong = "R"
        if following_strong in {"AN", "EN"}:
            following_strong = "R"
        for neutral_index in range(sequence_start, index):
            if left_strong == following_strong:
                extended[neutral_index]["type"] = left_strong
            else:
                extended[neutral_index]["type"] = _embedding_direction(
                    extended[neutral_index]["level"]
                )
        sequence_start = None

    # I1/I2: implicit embedding levels.
    for item in chars:
        if _embedding_direction(item["level"]) == "L":
            if item["type"] == "R":
                item["level"] += 1
            elif item["type"] != "L":
                item["level"] += 2
        elif item["type"] != "R":
            item["level"] += 1

    # L1 for trailing whitespace on a single line.
    should_reset = True
    for item in reversed(chars):
        if item["orig"] in {"B", "S"}:
            item["level"] = base
            should_reset = True
        elif should_reset and item["orig"] in {"BN", "WS"}:
            item["level"] = base
        else:
            should_reset = False

    # L2: reverse contiguous runs from the highest level to the lowest odd
    # level.  This is what puts RTL words in visual order while retaining LTR
    # numbers and Latin runs.
    highest = max(item["level"] for item in chars)
    lowest_odd = min(
        (item["level"] for item in chars if item["level"] % 2), default=62
    )
    for level in range(highest, lowest_odd - 1, -1):
        index = 0
        while index < len(chars):
            if chars[index]["level"] < level:
                index += 1
                continue
            end = index
            while end + 1 < len(chars) and chars[end + 1]["level"] >= level:
                end += 1
            chars[index : end + 1] = reversed(chars[index : end + 1])
            index = end + 1

    # L4: mirror common brackets when their resolved direction is RTL.
    for item in chars:
        if unicodedata.mirrored(item["ch"]) and _embedding_direction(item["level"]) == "R":
            item["ch"] = _MIRRORED.get(item["ch"], item["ch"])

    return "".join(item["ch"] for item in chars)


def _bidi_reorder_fallback(text: str) -> str:
    """Reorder an already-reshaped string for an LTR renderer.

    Single-line Persian UI text is handled by the standard-library UBA subset
    above.  Newlines are processed independently.  Explicit embedding or
    override controls require the optional full bidi backend.
    """
    if _contains_explicit_bidi(text):
        raise ValueError(
            "The built-in bidi fallback does not support explicit embeddings "
            "or overrides; install python-bidi."
        )
    # Keep line separators in place and shape each paragraph independently.
    pieces = text.splitlines(keepends=True)
    if not pieces:
        return text
    result: list[str] = []
    for piece in pieces:
        ending = ""
        body = piece
        if piece.endswith("\r\n"):
            body, ending = piece[:-2], "\r\n"
        elif piece.endswith(("\n", "\r")):
            body, ending = piece[:-1], piece[-1]
        result.append(_bidi_single_line(body) + ending)
    return "".join(result)


# ---------------------------------------------------------------------------
# Optional full Unicode backends
# ---------------------------------------------------------------------------
try:  # pragma: no cover - depends on the optional packages being installed
    from arabic_reshaper import ArabicReshaper
    from bidi.algorithm import get_display as _lib_get_display

    # Keep combining marks and disable the optional Allah ligature so the
    # fallback and library path have the same deliberately small ligature set.
    _RESHAPER = ArabicReshaper(
        configuration={
            "delete_harakat": False,
            "delete_tatweel": False,
            "support_zwj": True,
            "support_ligatures": True,
            "arabic ligature allah": False,
        }
    )
    _lib_reshape = _RESHAPER.reshape
    _HAVE_LIBS = True
except Exception:  # pragma: no cover - exercised in minimal installations
    _lib_reshape = None
    _lib_get_display = None
    _HAVE_LIBS = False


def shape_logical_to_visual(text: str, force_fallback: bool = False) -> str:
    """Convert logical Persian text to the visual string for an LTR renderer.

    The recommended path is ``get_display(reshape(logical))``.  The fallback is
    useful for ordinary Persian UI strings on minimal Python installations;
    explicit bidi controls require the optional libraries.
    """
    if not text:
        return text
    if _HAVE_LIBS and not force_fallback:
        try:
            return _lib_get_display(_lib_reshape(text))
        except Exception:
            # A malformed optional-backend input should not prevent the
            # dependency-free path from handling ordinary Persian text.
            pass
    return _bidi_reorder_fallback(_reshape_fallback(text))


def available_backends() -> list[str]:
    backends = ["builtin"]
    if _HAVE_LIBS:
        backends.insert(0, "arabic-reshaper+python-bidi")
    return backends


if __name__ == "__main__":  # pragma: no cover
    samples = [
        "سلام دنیا",
        "سرعت ۱۲۰ کیلومتر بر ساعت",
        "منوی اصلی",
        "پلیس: توقف کنید!",
        "۱۰٪ تخفیف",
    ]
    for sample in samples:
        print(repr(sample), "->", repr(shape_logical_to_visual(sample)))
