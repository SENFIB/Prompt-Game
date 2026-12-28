#!/usr/bin/env python3
"""FarsiSaz — Persian subtitle/text styling tool for the game dub project.

Takes Persian lines (JSON list: {start, end, text, speaker?}) and produces:
  - styled subtitle card PNGs (1920x1080, transparent band + text)
  - a ready-to-use .ass subtitle file (font name + outline/shadow baked in)
  - a plain .srt file

Persian text is normalized (Arabic ي/ك -> ی/ک, tatweel removal, ZWNJ kept,
Latin punctuation -> Persian ، ؟ !) and correctly shaped/reshaped for PIL
rendering (arabic_reshaper + python-bidi, since libraqm is not assumed).

Fonts (bundled in farsisaz/fonts/, all free fonts — NOT Vazirmatn):
  shabnam  Shabnam (clean, modern subtitle font)        OFL
  samim    Samim (classic readable)                      OFL
  nastaliq Noto Nastaliq Urdu (elegant calligraphy)      OFL
  markazi  Markazi Text (bookish naskh, elegant)         OFL

Usage:
  python farsisaz.py samples.json --out out/ --font shabnam --bold
  python farsisaz.py --demo           # renders built-in demo lines in all fonts
"""
import argparse
import json
import os
import re
import sys

from PIL import Image, ImageDraw, ImageFont
import arabic_reshaper
from bidi.algorithm import get_display

try:
    import uharfbuzz
    import freetype
    import numpy as _np
    _HB_OK = True
except Exception:  # pragma: no cover
    _HB_OK = False

HERE = os.path.dirname(os.path.abspath(__file__))
FONT_DIR = os.path.join(HERE, "fonts")

FONTS = {
    "shabnam":  {"file": "Shabnam.ttf",  "bold": "Shabnam-Bold.ttf",  "medium": "Shabnam-Medium.ttf",
                 "line_factor": 1.55, "display": "Shabnam"},
    "samim":    {"file": "Samim.ttf",    "bold": "Samim-Bold.ttf",    "medium": "Samim-Medium.ttf",
                 "line_factor": 1.6,  "display": "Samim"},
    "nastaliq": {"file": "NotoNastaliqUrdu[wght].ttf", "bold": None, "medium": None,
                 "line_factor": 2.1,  "display": "Noto Nastaliq Urdu", "hb": True},
    "markazi":  {"file": "MarkaziText[wght].ttf", "bold": None, "medium": None,
                 "line_factor": 1.9,  "display": "Markazi Text", "hb": True},
}

# ---------------------------------------------------------------------------
# Persian text normalization ("Persian-izer" for raw game strings)
# ---------------------------------------------------------------------------
_FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


def persianize(text, fa_digits=True):
    if text is None:
        return ""
    t = str(text)
    t = t.replace("ي", "ی").replace("ك", "ک").replace("ـ", "")  # arabic ya/kaf, tatweel
    t = t.replace("ة", "ه").replace("ؤ", "و").replace("إ", "ا").replace("أ", "ا")
    t = re.sub(r"\s+", " ", t).strip()
    t = t.replace(" ,", "،").replace(",", "،").replace("?", "؟").replace(";", "؛").replace(":", "：")
    t = t.replace(":", "؛") if False else t  # (keep colon simple below)
    t = t.replace("：", ":")
    # normalize spaces around Persian punctuation
    t = re.sub(r"\s*،\s*", "، ", t)
    t = re.sub(r"\s*؟\s*", "؟", t)
    t = re.sub(r"\s*!\s*", "!", t)
    # hangul-ish double spaces / ZWNJ tidy: collapse "‌ " boundary oddities
    t = t.replace("‌ ", "‌").replace(" ‌", "‌")
    if fa_digits:
        t = t.translate(_FA_DIGITS)
    return t.strip()


def shape(text):
    """Visual-order shaped string for PIL (no raqm assumed)."""
    return get_display(arabic_reshaper.reshape(text))


# ---------------------------------------------------------------------------
# Font loading
# ---------------------------------------------------------------------------
def load_font(font_key, size, bold=False, medium=False):
    cfg = FONTS[font_key]
    fname = cfg["file"]
    if bold and cfg.get("bold"):
        fname = cfg["bold"]
    elif medium and cfg.get("medium"):
        fname = cfg["medium"]
    path = os.path.join(FONT_DIR, fname)
    font = ImageFont.truetype(path, size)
    # variable fonts (Nastaliq/Markazi): try to pick a heavier weight
    if bold:
        for name in ("Bold", "SemiBold", "Medium"):
            try:
                font.set_variation_by_name(name)
                break
            except Exception:
                continue
    return font


# ---------------------------------------------------------------------------
# HarfBuzz glyph renderer (for fonts that need true shaping, e.g. Nastaliq)
# ---------------------------------------------------------------------------
class HBFont:
    """Shape with HarfBuzz, rasterize glyph-by-glyph with FreeType."""

    def __init__(self, path, size, bold=False):
        self.size = size
        data = open(path, "rb").read()
        face = uharfbuzz.Face(data)
        self.hb = uharfbuzz.Font(face)
        self.hb.scale = (size << 6, size << 6)
        self.ft = freetype.Face(path)
        self.ft.set_pixel_sizes(0, size)
        if bold:
            for nm in ("Bold", "SemiBold", "Medium", "Regular"):
                try:
                    self.ft.set_variation_by_name(nm)
                    break
                except Exception:
                    continue
        try:
            self.ascender = self.ft.size.ascender >> 6
        except Exception:
            self.ascender = int(size * 1.1)

    def _shape(self, text):
        buf = uharfbuzz.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        uharfbuzz.shape(self.hb, buf)
        return buf.glyph_infos, buf.glyph_positions

    def width(self, text):
        _infos, pos = self._shape(text)
        return abs(sum(p.x_advance for p in pos)) >> 6

    def _glyph_img(self, gid, color):
        self.ft.load_glyph(gid)
        bmp = self.ft.glyph.bitmap
        w, rows, pitch = bmp.width, bmp.rows, bmp.pitch
        if w == 0 or rows == 0:
            return None, 0, 0
        arr = _np.frombuffer(bytes(bmp.buffer), dtype=_np.uint8)
        arr = arr.reshape(rows, abs(pitch))[:, :w]
        if pitch < 0:
            arr = arr[::-1]
        mask = Image.fromarray(_np.ascontiguousarray(arr), mode="L")
        img = Image.new("RGBA", (w, rows), color)
        img.putalpha(mask)
        return img, self.ft.glyph.bitmap_left, self.ft.glyph.bitmap_top

    def draw_centered(self, img, text, cx, baseline_y, color=(255, 255, 255, 255),
                      shadow=(0, 0, 0, 220), shadow_dx=3, shadow_dy=3):
        infos, pos = self._shape(text)
        total = sum(p.x_advance for p in pos)
        start_x = cx - (total >> 6) / 2.0
        for layer_dx, layer_dy, layer_color in (
                (shadow_dx, shadow_dy, shadow), (0, 0, color)):
            pen_x = float(start_x)
            for info, p in zip(infos, pos):
                gimg, left, top = self._glyph_img(info.codepoint, layer_color)
                if gimg is not None:
                    gx = int(round(pen_x)) + (p.x_offset >> 6) + left + layer_dx
                    gy = int(baseline_y) - top - (p.y_offset >> 6) + layer_dy
                    img.alpha_composite(gimg, (gx, gy))
                pen_x += p.x_advance / 64.0
        return abs(total) >> 6


def wrap_lines_hb(hbfont, text, max_width):
    words = text.split()
    lines, cur = [], []
    for w in words:
        trial = " ".join(cur + [w])
        if cur and hbfont.width(trial) > max_width:
            lines.append(" ".join(cur))
            cur = [w]
        else:
            cur.append(w)
    if cur:
        lines.append(" ".join(cur))
    return lines


# ---------------------------------------------------------------------------
# Wrapping for shaped Persian
# ---------------------------------------------------------------------------
def wrap_lines(draw, text, font, max_width):
    words = text.split()
    if not words:
        return []
    lines, cur = [], []
    for w in words:
        trial = " ".join(cur + [w])
        width = draw.textlength(shape(trial), font=font)
        if cur and width > max_width:
            lines.append(" ".join(cur))
            cur = [w]
        else:
            cur.append(w)
    if cur:
        lines.append(" ".join(cur))
    return lines


# ---------------------------------------------------------------------------
# Subtitle card rendering
# ---------------------------------------------------------------------------
def render_card_hb(text, font_key, bold=True, size=64, W=1920, H=1080,
                   band=True, position="bottom"):
    cfg = FONTS[font_key]
    path = os.path.join(FONT_DIR, cfg["file"])
    hb = HBFont(path, size, bold=bold)
    lf = cfg["line_factor"]
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    max_w = int(W * 0.84)
    lines = wrap_lines_hb(hb, text, max_w)
    line_h = int(size * lf)
    block_h = line_h * len(lines)
    if position == "bottom":
        y0 = H - int(H * 0.07) - block_h
    elif position == "top":
        y0 = int(H * 0.06)
    else:
        y0 = (H - block_h) // 2
    if band and lines:
        pad_x, pad_y = 42, int(line_h * 0.30)
        widths = [hb.width(l) for l in lines]
        bw = int(max(widths)) + pad_x * 2
        bx = (W - bw) // 2
        by = y0 - pad_y + (hb.ascender - size) // 2
        draw.rounded_rectangle([bx, by, bx + bw, by + block_h + pad_y * 2],
                               radius=26, fill=(0, 0, 0, 185))
    for i, line in enumerate(lines):
        baseline = y0 + i * line_h + hb.ascender
        hb.draw_centered(img, line, W / 2, baseline)
    return img


def render_card(text, font_key="shabnam", bold=True, size=64, W=1920, H=1080,
                band=True, text_color=(255, 255, 255), position="bottom"):
    if FONTS[font_key].get("hb") and _HB_OK:
        return render_card_hb(text, font_key, bold=bold, size=size, W=W, H=H,
                              band=band, position=position)
    font = load_font(font_key, size, bold=bold)
    lf = FONTS[font_key]["line_factor"]
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    max_w = int(W * 0.84)
    lines = wrap_lines(draw, text, font, max_w)
    line_h = int(size * lf)
    block_h = line_h * len(lines)
    if position == "bottom":
        y0 = H - int(H * 0.07) - block_h
    elif position == "top":
        y0 = int(H * 0.06)
    else:  # center
        y0 = (H - block_h) // 2
    if band and lines:
        pad_x, pad_y = 42, int(line_h * 0.28)
        widths = [draw.textlength(shape(l), font=font) for l in lines]
        bw = int(max(widths)) + pad_x * 2
        bx = (W - bw) // 2
        by = y0 - pad_y
        # rounded translucent band
        draw.rounded_rectangle([bx, by, bx + bw, by + block_h + pad_y * 2],
                               radius=26, fill=(0, 0, 0, 185))
    for i, line in enumerate(lines):
        s = shape(line)
        w = draw.textlength(s, font=font)
        x = (W - w) / 2
        y = y0 + i * line_h
        # shadow
        draw.text((x + 3, y + 3), s, font=font, fill=(0, 0, 0, 220))
        draw.text((x, y), s, font=font, fill=text_color,
                  stroke_width=max(1, size // 28), stroke_fill=(0, 0, 0, 255))
    return img


def render_title(text, font_key="nastaliq", size=120, W=1920, H=1080):
    return render_card(text, font_key=font_key, bold=True, size=size, W=W, H=H,
                       band=False, position="center")


# ---------------------------------------------------------------------------
# ASS / SRT export
# ---------------------------------------------------------------------------
def ass_time(sec):
    h = int(sec // 3600); m = int(sec % 3600 // 60); s = sec % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def srt_time(sec):
    ms = int(round((sec - int(sec)) * 1000))
    s = int(sec) % 60; m = int(sec // 60) % 60; h = int(sec // 3600)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def write_ass(path, lines, font_key="shabnam", font_size=64, bold=False):
    cfg = FONTS[font_key]
    # ASS bold flag: -1 = bold
    bold_flag = -1 if bold else 0
    header = f"""[Script Info]
Title: FarsiSaz subtitles ({font_key})
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
ScaledBorderAndShadow: yes
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Main,{cfg['display']},{font_size},&H00FFFFFF,&H0000FFFF,&H00000000,&H96000000,{bold_flag},0,0,0,100,100,0,0,1,2.5,1.2,2,30,30,42,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    events = []
    for ln in lines:
        txt = str(ln.get("text", "")).replace("\n", "\\N")
        events.append(
            f"Dialogue: 0,{ass_time(float(ln.get('start', 0)))},{ass_time(float(ln.get('end', 0)))},Main,,0,0,0,,{txt}")
    with open(path, "w", encoding="utf-8") as f:
        f.write(header + "\n".join(events) + "\n")


def write_srt(path, lines):
    out = []
    for i, ln in enumerate(lines, 1):
        out.append(f"{i}\n{srt_time(float(ln.get('start', 0)))} --> {srt_time(float(ln.get('end', 0)))}\n{ln.get('text','')}\n")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(out))


# ---------------------------------------------------------------------------
# Demo / CLI
# ---------------------------------------------------------------------------
DEMO_LINES = [
    {"start": 0.0, "end": 4.0,
     "text": "مرکز، مظنون از جاده منحرف شد و داره بدون کنترل رانندگی می‌کنه، درخواست نیروی کمکی برای تعقیب دارم"},
    {"start": 5.0, "end": 8.0,
     "text": "راننده، بزن کنار و ماشین رو متوقف کن. تکرار می‌کنم. بزن کنار و متوقف شو."},
    {"start": 9.5, "end": 13.0,
     "text": "و حالا چه لحظه‌ای! تعقیب با سرعتی باورنکردنی ادامه داره و همه منتظرن ببینن تهش چی میشه"},
]


def build(lines_raw, out_dir, font_key="shabnam", bold=True):
    os.makedirs(out_dir, exist_ok=True)
    lines = []
    for ln in lines_raw:
        item = dict(ln)
        item["text"] = persianize(ln.get("text", ""))
        lines.append(item)
    mono = ImageDraw.Draw(Image.new("RGBA", (8, 8)))
    for i, ln in enumerate(lines, 1):
        card = render_card(ln["text"], font_key=font_key, bold=bold)
        card.save(os.path.join(out_dir, f"card_{i:02d}.png"))
    write_ass(os.path.join(out_dir, "subtitles.ass"), lines,
              font_key=font_key, bold=bold)
    write_srt(os.path.join(out_dir, "subtitles.srt"), lines)
    return lines


DEMO_FONTS = ["shabnam", "samim"]  # user-approved pair (2026-12-28)


def demo(out_root="farsisaz/demo_out"):
    sheet_items = []
    for fk in DEMO_FONTS:
        out_dir = os.path.join(out_root, fk)
        build(DEMO_LINES, out_dir, font_key=fk, bold=True)
        # title card for this font
        title = render_title("تعقیب و گریز", font_key=fk, size=110)
        title.save(os.path.join(out_dir, "title.png"))
        # sheet strip: first line card scaled
        c = Image.open(os.path.join(out_dir, "card_01.png")).resize((960, 540))
        sheet_items.append((fk, c))
    # contact sheet: two chosen fonts side by side
    W, Hh = 1920, 600
    sheet = Image.new("RGBA", (W, Hh), (28, 28, 34, 255))
    d = ImageDraw.Draw(sheet)
    small = ImageFont.load_default()
    pos = [(0, 30), (960, 30)]
    labels = {"shabnam": "SHABNAM (primary)", "samim": "SAMIM (alternate)"}
    for (fk, c), (x, y) in zip(sheet_items, pos):
        paste = Image.new("RGBA", (960, 540), (70, 76, 92, 255))
        paste.alpha_composite(c)
        sheet.alpha_composite(paste, (x, y))
        d.text((x + 14, y - 18), labels.get(fk, fk.upper()), font=small,
               fill=(255, 255, 120, 255))
    sheet_path = os.path.join(out_root, "contact_sheet.png")
    sheet.save(sheet_path)
    print(f"demo done -> {out_root} ; sheet: {sheet_path}")


def main():
    ap = argparse.ArgumentParser(description="FarsiSaz Persian subtitle styler")
    ap.add_argument("input", nargs="?", help="JSON lines file [{start,end,text}]")
    ap.add_argument("--out", default="farsisaz/out")
    ap.add_argument("--font", default="shabnam", choices=list(FONTS))
    ap.add_argument("--no-bold", action="store_true")
    ap.add_argument("--demo", action="store_true")
    args = ap.parse_args()
    if args.demo:
        demo(args.out if args.out != "farsisaz/out" else "farsisaz/demo_out")
        return
    if not args.input:
        ap.error("input JSON or --demo required")
    with open(args.input, encoding="utf-8") as f:
        data = json.load(f)
    lines = data["lines"] if isinstance(data, dict) else data
    build(lines, args.out, font_key=args.font, bold=not args.no_bold)
    print(f"done -> {args.out}")


if __name__ == "__main__":
    main()
