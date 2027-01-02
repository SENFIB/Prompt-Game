import sys, os, json, re, unicodedata
sys.path.insert(0,'scripts'); sys.path.insert(0,'work/BNDLExplorer')
from bndl3 import read_bundle, write_bundle, parse_language, build_language
from arabic_reshaper import ArabicReshaper
from bidi.algorithm import get_display

HARAKAT = re.compile(r'[ً-ْٰ]')
EMP_PATTERNS = ['ای‌ام‌پی','ای ام پی','ایم‌پی','ایام‌پی']
def strip_h(s): return HARAKAT.sub('', s)
def fix_emp(s):
    for p in EMP_PATTERNS: s = s.replace(p, 'پالس الکترومغناطیسی')
    return re.sub(r'\bEMP\b', 'پالس الکترومغناطیسی', s)
r = ArabicReshaper(configuration={'delete_harakat': False})
def shape_line(seg):
    return get_display(r.reshape(fix_emp(strip_h(seg)))) if seg.strip() else seg

# base = v30 LANGUAGE (v23 + v29/v30 surgeries), only legal-range ids replaced
lb = read_bundle('work/output_pkg_v30/LANGUAGE/0001.BNDL')
lang, ents = parse_language(lb['entries'][0].chunks[0])
tmap = {e[0]: e for e in ents}
v30chars = set(''.join(e[1] for e in ents))

legal = {int(k): v for k, v in json.load(open('work/legal_full_v31.json', encoding='utf-8')).items()}
n = 0
for sid, fa in legal.items():
    if sid not in tmap:
        print('MISSING ID', sid); continue
    fa = fa.replace('«', '"').replace('»', '"').replace(chr(0x621), '')
    tmap[sid][1] = '\n'.join(shape_line(line).replace(chr(0x640), '') for line in fa.split('\n'))
    n += 1
print('legal ids replaced:', n)

os.makedirs('work/output_pkg_v31/LANGUAGE', exist_ok=True)
write_bundle('work/output_pkg_v31/LANGUAGE/0001.BNDL', lb, {0: [build_language(lang, ents)]})

# verify
lb2 = read_bundle('work/output_pkg_v31/LANGUAGE/0001.BNDL')
_, ents2 = parse_language(lb2['entries'][0].chunks[0])
newchars = set(''.join(e[1] for e in ents2)) - v30chars
print('new chars vs v30 (tofu risk):', sorted(hex(ord(c)) for c in newchars))
heavy = []
for e in ents2:
    if 1270100 <= e[0] <= 1270500 and len(e[1]) > 300:
        lat = sum(1 for c in e[1] if c.isascii() and c.isalpha())
        if lat > 0.35 * len(e[1]): heavy.append(e[0])
print('latin-heavy legal ids remaining:', heavy)
