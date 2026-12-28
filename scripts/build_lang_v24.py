import sys, os, json, re, unicodedata, csv
sys.path.insert(0,'scripts'); sys.path.insert(0,'work/BNDLExplorer')
from bndl3 import read_bundle, write_bundle, parse_language, build_language
from arabic_reshaper import ArabicReshaper
from bidi.algorithm import get_display
from PIL import ImageFont

HARAKAT = re.compile(r'[\u064b-\u0652\u0670]')
EMP_PATTERNS = ['ای‌ام‌پی','ای ام پی','ایم‌پی','ایام‌پی']
def strip_h(s): return HARAKAT.sub('', s)
def fix_emp(s):
    for p in EMP_PATTERNS: s = s.replace(p, 'پالس الکترومغناطیسی')
    return re.sub(r'\bEMP\b', 'پالس الکترومغناطیسی', s)
r = ArabicReshaper(configuration={'delete_harakat': False})
def shape_line(seg):
    return get_display(r.reshape(fix_emp(strip_h(seg)))) if seg.strip() else seg

FONT = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 100)
_wc = {}
def cw(ch):
    if ch not in _wc:
        try: _wc[ch] = FONT.getlength(ch)
        except Exception: _wc[ch] = 55.0
    return _wc[ch]
def width(text): return sum(cw(c) for c in text)

eng = {}
with open('work/output/english_strings.csv', newline='', encoding='utf-8') as f:
    for row in csv.DictReader(f): eng[int(row['id_dec'])] = row['english']

shaped = {int(k): v for k, v in json.load(open('work/output/shaped_v19.json', encoding='utf-8')).items()}
display = {}
if os.path.exists('work/output/translations_v5_display.json'):
    display = {int(k): v for k, v in json.load(open('work/output/translations_v5_display.json', encoding='utf-8')).items()}
def logical(sid):
    if sid in display: return display[sid]
    return unicodedata.normalize('NFKC', shaped[sid][::-1])

OVERRIDES = {
    121013: 'کاری از تیم اسمایرو (ESMAIRO)',
    743030: 'کاری از تیم اسمایرو (ESMAIRO)',
    743034: 'کاری از تیم اسمایرو (ESMAIRO)',
    334821: 'تیم اسمایرو',
    121014: 'تقدیم می‌کند',
    289091: 'تقدیم می‌کند',
}
def fix_text(sid, txt):
    if sid in OVERRIDES: return OVERRIDES[sid]
    txt = txt.replace('اینترسپتورها','ویژه‌ها').replace('اینترسپتور','ویژه')
    txt = txt.replace('اینترسپترها','ویژه‌ها').replace('اینترسپتر','ویژه')
    txt = re.sub(r'(?i)interceptors?', 'ویژه', txt)
    return txt

def budget_for(sid):
    en = eng.get(sid, '')
    if '\n' in en:
        return max(width(ln) for ln in en.split('\n')) * 1.02
    if sid >= 600000:
        return width('x' * 46)
    return width('x' * 60)

def wrap_segment(seg, budget):
    words = seg.split()
    if not words: return ['']
    lines, cur = [], ''
    for w in words:
        cand = w if not cur else cur + ' ' + w
        if cur and width(shape_line(cand)) > budget:
            lines.append(cur); cur = w
        else:
            cur = cand
    if cur: lines.append(cur)
    return lines

PKG = 'work/output_pkg_v24'
lb = read_bundle(os.path.join(PKG, 'LANGUAGE/0001.BNDL'))
lang, ents = parse_language(lb['entries'][0].chunks[0])
tmap = {e[0]: e for e in ents}
nwrap = 0
for sid in shaped:
    if sid not in tmap: continue
    txt = fix_text(sid, logical(sid))
    paras = txt.split('\n')
    if sid in OVERRIDES:
        out_lines = [shape_line(p) for p in paras]
    else:
        b = budget_for(sid)
        out_lines = []
        for p in paras:
            if p.strip():
                out_lines.extend(shape_line(ln) for ln in wrap_segment(p, b))
            else:
                out_lines.append('')
    new = '\n'.join(out_lines)
    if new != tmap[sid][1]: nwrap += 1
    tmap[sid][1] = new
write_bundle(os.path.join(PKG, 'LANGUAGE/0001.BNDL'), lb, {0: [build_language(lang, ents)]})
print('LANGUAGE v24 written; strings changed vs v19-shaped:', nwrap)
# sanity: splash + a wrapped dialogue sample
_, ents2 = parse_language(read_bundle(os.path.join(PKG,'LANGUAGE/0001.BNDL'))['entries'][0].chunks[0])
tm = {e[0]: e[1] for e in ents2}
for sid in (121013, 743034):
    print(sid, '->', unicodedata.normalize('NFKC', tm[sid][::-1]))
multi = [(s, v) for s, v in tm.items() if v.count('\n') >= 2][:2]
for sid, v in multi:
    print('sample', sid)
    for ln in v.split('\n')[:4]:
        print('   ', unicodedata.normalize('NFKC', ln[::-1])[:70])
